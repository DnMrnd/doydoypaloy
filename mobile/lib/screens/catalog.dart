import 'dart:convert';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:uuid/uuid.dart';

import '../models/records.dart';
import '../providers/session.dart';
import '../routing/navigation.dart';
import '../utilities/formatters.dart';
import '../widgets/content.dart';
import 'request_detail.dart';

class CatalogScreen extends StatefulWidget {
  const CatalogScreen({super.key});

  @override
  State<CatalogScreen> createState() => _CatalogScreenState();
}

class _CatalogScreenState extends State<CatalogScreen> {
  String _query = '';

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
          child: TextField(
            decoration: const InputDecoration(
              labelText: 'Search documents',
              prefixIcon: Icon(Icons.search),
            ),
            textInputAction: TextInputAction.search,
            onSubmitted: (value) => setState(() => _query = value.trim()),
          ),
        ),
        Expanded(
          child: PagedRecords(
            key: ValueKey(_query),
            load: (page) =>
                api.page('documents/', page, filters: {'search': _query}),
            empty: 'No documents match your search.',
            builder: (context, row, _) => Card(
              child: ListTile(
                leading: const Icon(Icons.description_outlined),
                title: Text(row['name'] as String),
                subtitle: Text('${row['processing_days']} estimated days'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () =>
                    openScreen<void>(context, DocumentScreen(row['id'] as int)),
              ),
            ),
          ),
        ),
      ],
    );
  }
}

class DocumentScreen extends StatelessWidget {
  const DocumentScreen(this.id, {super.key, this.correction});
  final int id;
  final RecordRequest? correction;

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: const Text('Document details')),
      body: RemoteContent(
        load: () async => CatalogDocument(await api.object('documents/$id/')),
        builder: (context, document, _) {
          final row = document.data;
          return [
            Text(
              document.name,
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const SizedBox(height: 8),
            Text(row['description'] as String),
            const SizedBox(height: 16),
            Section('Processing information', [
              Text(
                'Estimated processing time: ${row['processing_days']} day(s)',
              ),
              Text(
                row['fee'] == null
                    ? 'Fee: No fee configured'
                    : 'Fee: ₱${row['fee']}',
              ),
              Text('Maximum copies: ${document.maxCopies}'),
              if ((row['guidelines'] as String).isNotEmpty) ...[
                const SizedBox(height: 8),
                Text(row['guidelines'] as String),
              ],
            ]),
            Section('Requirements', [
              if (document.requirements.isEmpty)
                const Text('No supporting requirements are listed.'),
              for (final item in document.requirements)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(
                    item['attachment_required'] == true
                        ? Icons.attach_file
                        : Icons.info_outline,
                  ),
                  title: Text(item['name'] as String),
                  subtitle: Text(item['instructions'] as String),
                  trailing: item['attachment_required'] == true
                      ? const Text('Required')
                      : null,
                ),
            ]),
            FilledButton.icon(
              icon: const Icon(Icons.add),
              label: Text(
                correction == null
                    ? 'Request this document'
                    : 'Start corrected request',
              ),
              onPressed: () => openScreen<void>(
                context,
                SubmissionScreen(document, correction: correction),
              ),
            ),
          ];
        },
      ),
    );
  }
}

class SubmissionScreen extends StatefulWidget {
  const SubmissionScreen(this.document, {super.key, this.correction});
  final CatalogDocument document;
  final RecordRequest? correction;

  @override
  State<SubmissionScreen> createState() => _SubmissionScreenState();
}

class _SubmissionScreenState extends State<SubmissionScreen> {
  final _form = GlobalKey<FormState>();
  late final _copies = TextEditingController(
    text: '${widget.correction?.data['copies'] ?? 1}',
  );
  late final _purpose = TextEditingController(
    text: widget.correction?.data['purpose'] as String?,
  );
  late final _remarks = TextEditingController(
    text: widget.correction?.data['remarks'] as String?,
  );
  List<Upload> _uploads = [];
  String? _attempt;
  String? _key;
  String? _error;
  bool _pending = false;

  @override
  void dispose() {
    _copies.dispose();
    _purpose.dispose();
    _remarks.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    final missing = widget.document.requirements.where(
      (item) =>
          item['attachment_required'] == true &&
          !_uploads.any((file) => file.requirementId == item['id']),
    );
    if (missing.isNotEmpty) {
      setState(() => _error = 'Attach a file for ${missing.first['name']}.');
      return;
    }
    final api = context.read<Session>().api;
    final data = jsonEncode([
      _copies.text,
      _purpose.text,
      _remarks.text,
      for (final file in _uploads) [file.path, file.requirementId],
    ]);
    if (_attempt != data) {
      _attempt = data;
      _key = const Uuid().v4();
    }
    setState(() {
      _pending = true;
      _error = null;
    });
    try {
      final item = await api.submit(
        document: widget.document.id,
        copies: int.parse(_copies.text.trim()),
        purpose: _purpose.text.trim(),
        remarks: _remarks.text.trim(),
        key: _key!,
        uploads: _uploads,
        correctedFrom: widget.correction?.id,
      );
      if (mounted) {
        Navigator.of(context).pushReplacement(
          MaterialPageRoute<void>(builder: (_) => SubmissionConfirmation(item)),
        );
      }
    } catch (error) {
      if (mounted) setState(() => _error = '$error');
    } finally {
      if (mounted) setState(() => _pending = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('New document request')),
    body: Form(
      key: _form,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(
            widget.document.name,
            style: Theme.of(context).textTheme.titleLarge,
          ),
          if (widget.correction != null)
            Text('Correcting ${widget.correction!.number}'),
          const SizedBox(height: 16),
          TextFormField(
            controller: _copies,
            enabled: !_pending,
            keyboardType: TextInputType.number,
            decoration: const InputDecoration(labelText: 'Number of copies'),
            validator: (value) {
              final count = int.tryParse(value?.trim() ?? '');
              return count == null ||
                      count < 1 ||
                      count > widget.document.maxCopies
                  ? 'Enter between 1 and ${widget.document.maxCopies} copies.'
                  : null;
            },
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _purpose,
            enabled: !_pending,
            decoration: const InputDecoration(labelText: 'Purpose'),
            maxLength: 500,
            maxLines: 2,
            validator: requiredText,
          ),
          TextFormField(
            controller: _remarks,
            enabled: !_pending,
            decoration: const InputDecoration(
              labelText: 'Additional remarks (optional)',
            ),
            maxLength: 2000,
            maxLines: 2,
          ),
          if (!const bool.fromEnvironment('DISABLE_UPLOADS'))
            OutlinedButton.icon(
              onPressed: _pending
                  ? null
                  : () async {
                      final selected = await openScreen<List<Upload>>(
                        context,
                        AttachmentPickerScreen(
                          widget.document.requirements,
                          _uploads,
                          pick:
                              context.read<PickAttachment?>() ?? pickAttachment,
                        ),
                      );
                      if (mounted && selected != null) {
                        setState(() => _uploads = selected);
                      }
                    },
              icon: const Icon(Icons.attach_file),
              label: Text('Supporting attachments (${_uploads.length})'),
            ),
          for (final item in _uploads)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 4),
              child: Text(item.name, overflow: TextOverflow.ellipsis),
            ),
          if (_error != null)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Text(
                _error!,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ),
          const SizedBox(height: 12),
          FilledButton(
            onPressed: _pending ? null : _submit,
            child: Text(_pending ? 'Submitting…' : 'Submit request'),
          ),
        ],
      ),
    ),
  );
}

typedef PickAttachment = Future<Upload?> Function(int? requirementId);

Future<Upload?> pickAttachment(int? requirementId) async {
  final result = await FilePicker.platform.pickFiles(
    type: FileType.custom,
    allowedExtensions: const ['pdf', 'jpg', 'jpeg', 'png'],
  );
  if (result == null) return null;
  final file = result.files.single;
  final path = file.path;
  if (path == null || file.size < 1 || file.size > 5 * 1024 * 1024) {
    throw const FormatException('Choose a file up to 5 MB.');
  }
  return Upload(file.name, path, file.size, requirementId);
}

class AttachmentPickerScreen extends StatefulWidget {
  const AttachmentPickerScreen(
    this.requirements,
    this.initial, {
    super.key,
    this.pick = pickAttachment,
  });
  final List<Json> requirements;
  final List<Upload> initial;
  final PickAttachment pick;

  @override
  State<AttachmentPickerScreen> createState() => _AttachmentPickerScreenState();
}

class _AttachmentPickerScreenState extends State<AttachmentPickerScreen> {
  late final _files = [...widget.initial];
  bool _picking = false;

  Future<void> _pick(int? requirementId) async {
    setState(() => _picking = true);
    try {
      final file = await widget.pick(requirementId);
      if (file == null || !mounted) return;
      setState(() {
        if (requirementId != null) {
          _files.removeWhere((item) => item.requirementId == requirementId);
        }
        if (_files.length >= 5) {
          showFeedback(context, 'Attach a maximum of five files.');
        } else {
          _files.add(file);
        }
      });
    } catch (error) {
      if (mounted) showFeedback(context, error);
    } finally {
      if (mounted) setState(() => _picking = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Supporting attachments')),
    body: ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Text('Choose PDF, JPEG or PNG files up to 5 MB each.'),
        const SizedBox(height: 12),
        for (final requirement in widget.requirements)
          ListTile(
            title: Text(requirement['name'] as String),
            subtitle: Text(
              requirement['attachment_required'] == true
                  ? 'Required attachment'
                  : 'Optional attachment',
            ),
            trailing: TextButton(
              onPressed: _picking
                  ? null
                  : () => _pick(requirement['id'] as int),
              child: const Text('Choose file'),
            ),
          ),
        OutlinedButton.icon(
          onPressed: _picking || _files.length >= 5 ? null : () => _pick(null),
          icon: const Icon(Icons.add),
          label: const Text('Add another attachment'),
        ),
        for (final file in _files)
          ListTile(
            title: Text(file.name),
            subtitle: Text('${(file.bytes / 1024).ceil()} KB'),
            trailing: IconButton(
              tooltip: 'Remove ${file.name}',
              onPressed: _picking
                  ? null
                  : () => setState(() => _files.remove(file)),
              icon: const Icon(Icons.close),
            ),
          ),
        FilledButton(
          onPressed: _picking
              ? null
              : () => Navigator.pop(context, [..._files]),
          child: const Text('Use attachments'),
        ),
      ],
    ),
  );
}

class SubmissionConfirmation extends StatelessWidget {
  const SubmissionConfirmation(this.item, {super.key});
  final RecordRequest item;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Submission confirmation')),
    body: Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.check_circle_outline, size: 64),
            const SizedBox(height: 16),
            Text(
              'Request submitted',
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const SizedBox(height: 8),
            SelectableText(item.number),
            const SizedBox(height: 20),
            FilledButton(
              onPressed: () =>
                  openScreen<void>(context, RequestDetailScreen(item.id)),
              child: const Text('View request'),
            ),
            TextButton(
              onPressed: () =>
                  Navigator.popUntil(context, (route) => route.isFirst),
              child: const Text('Back to dashboard'),
            ),
          ],
        ),
      ),
    ),
  );
}
