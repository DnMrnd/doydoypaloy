import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';
import 'package:provider/provider.dart';

import '../models/records.dart';
import '../providers/session.dart';
import '../routing/navigation.dart';
import '../utilities/formatters.dart';
import '../widgets/content.dart';
import 'catalog.dart';

class RequestDetailScreen extends StatelessWidget {
  const RequestDetailScreen(this.id, {super.key});
  final int id;

  @override
  Widget build(BuildContext context) {
    final session = context.read<Session>();
    final isStudent = session.account!.isStudent;
    return Scaffold(
      appBar: AppBar(title: const Text('Request details')),
      body: RemoteContent(
        load: () async =>
            RecordRequest(await session.api.object('requests/$id/')),
        builder: (context, item, refresh) => [
          Text(item.document, style: Theme.of(context).textTheme.headlineSmall),
          const SizedBox(height: 6),
          SelectableText(item.number),
          const SizedBox(height: 8),
          Align(
            alignment: Alignment.centerLeft,
            child: StatusBadge(item.status, item.label),
          ),
          const SizedBox(height: 16),
          Section('Submission', [
            Text('Copies: ${item.data['copies']}'),
            Text('Purpose: ${item.data['purpose']}'),
            if ((item.data['remarks'] as String).isNotEmpty)
              Text('Remarks: ${item.data['remarks']}'),
            Text('Submitted: ${dateLabel(context, item.data['submitted_at'])}'),
            Text(
              'Latest update: ${dateLabel(context, item.data['updated_at'])}',
            ),
          ]),
          if (item.data['student'] case final Json student when !isStudent)
            Section('Student', [
              Text('${student['name']} · ${student['student_id']}'),
              Text('${student['program']} · Year ${student['year_level']}'),
              Text(student['department'] as String),
              if ((student['email'] as String).isNotEmpty)
                Text(student['email'] as String),
              if ((student['contact_number'] as String).isNotEmpty)
                Text(student['contact_number'] as String),
            ]),
          if (item.releaseInstructions.isNotEmpty)
            Section('Release instructions', [Text(item.releaseInstructions)]),
          Section('Supporting attachments', [
            if (item.attachments.isEmpty) const Text('No attachments.'),
            for (final attachment in item.attachments)
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.attach_file),
                title: Text(attachment['filename'] as String),
                trailing: const Icon(Icons.visibility_outlined),
                onTap: () => openScreen<void>(
                  context,
                  AttachmentReviewScreen(attachment),
                ),
              ),
          ]),
          if (!isStudent)
            Section('Requirements at submission', [
              for (final entry in jsonRows(item.data['requirements']))
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(entry['name'] as String),
                  subtitle: Text(entry['instructions'] as String),
                  trailing: entry['attachment_required'] == true
                      ? const Text('Required')
                      : null,
                ),
              if (jsonRows(item.data['requirements']).isEmpty)
                const Text('No requirements were configured.'),
            ]),
          if (!isStudent) StaffActions(item: item, refresh: refresh),
          if (isStudent && item.status == 'rejected')
            FilledButton(
              onPressed: () => openScreen<void>(
                context,
                DocumentScreen(item.documentId, correction: item),
              ),
              child: const Text('Submit a corrected request'),
            ),
          Section('Request history', [
            for (final event in item.history)
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.radio_button_checked, size: 19),
                title: Text(event['label'] as String),
                subtitle: Text(
                  [
                    dateLabel(context, event['created_at']),
                    if (event['actor'] != null) event['actor'] as String,
                    if ((event['remarks'] as String).isNotEmpty)
                      event['remarks'] as String,
                  ].join('\n'),
                ),
              ),
          ]),
        ],
      ),
    );
  }
}

class AttachmentReviewScreen extends StatelessWidget {
  const AttachmentReviewScreen(this.attachment, {super.key});
  final Json attachment;

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    final name = attachment['filename'] as String;
    final mime = attachment['content_type'] as String;
    final id = attachment['id'] as int;
    return Scaffold(
      appBar: AppBar(title: Text(name)),
      body: RemoteContent(
        load: () => api.download(id),
        builder: (context, bytes, _) => [
          if (mime.startsWith('image/'))
            Image.memory(
              Uint8List.fromList(bytes),
              fit: BoxFit.contain,
              semanticLabel: name,
            )
          else
            Section('PDF attachment', [
              Text(name),
              const SizedBox(height: 10),
              FilledButton.icon(
                onPressed: () async {
                  try {
                    final cache = await getTemporaryDirectory();
                    final file = File(
                      '${cache.path}/records-attachment-$id.pdf',
                    );
                    await file.writeAsBytes(bytes, flush: true);
                    final opened = await OpenFilex.open(file.path, type: mime);
                    if (context.mounted && opened.type != ResultType.done) {
                      showFeedback(context, opened.message);
                    }
                  } catch (error) {
                    if (context.mounted) showFeedback(context, error);
                  }
                },
                icon: const Icon(Icons.open_in_new),
                label: const Text('Open PDF viewer'),
              ),
            ]),
        ],
      ),
    );
  }
}

class StaffActions extends StatefulWidget {
  const StaffActions({super.key, required this.item, required this.refresh});
  final RecordRequest item;
  final VoidCallback refresh;

  @override
  State<StaffActions> createState() => _StaffActionsState();
}

class _StaffActionsState extends State<StaffActions> {
  bool _busy = false;

  Future<void> _update(String action, Json body) async {
    final api = context.read<Session>().api;
    setState(() => _busy = true);
    try {
      await api.send('POST', 'requests/${widget.item.id}/$action/', body: body);
      if (mounted) widget.refresh();
    } catch (error) {
      if (mounted) showFeedback(context, error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<bool> _confirmVerification() async =>
      await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Accept for processing?'),
          content: const Text(
            'Confirm that you checked every requirement and the request is complete.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Confirm'),
            ),
          ],
        ),
      ) ??
      false;

  @override
  Widget build(BuildContext context) {
    final actions = switch (widget.item.status) {
      'submitted' => [
        FilledButton(
          onPressed: _busy ? null : () => _update('verify', {}),
          child: const Text('Start verification'),
        ),
      ],
      'under_verification' => [
        FilledButton(
          onPressed: _busy
              ? null
              : () async {
                  if (await _confirmVerification() && mounted) {
                    await _update('process', {'complete': true});
                  }
                },
          child: const Text('Accept for processing'),
        ),
        OutlinedButton(
          onPressed: _busy
              ? null
              : () async {
                  final reason = await showDialog<String>(
                    context: context,
                    builder: (_) => const _ActionDialog(
                      'Reject request',
                      'Rejection reason',
                      'Reject and notify',
                    ),
                  );
                  if (reason != null && mounted) {
                    await _update('reject', {'remarks': reason});
                  }
                },
          child: const Text('Reject request'),
        ),
      ],
      'for_processing' => [
        FilledButton(
          onPressed: _busy
              ? null
              : () async {
                  final instructions = await showDialog<String>(
                    context: context,
                    builder: (_) => const _ActionDialog(
                      'Ready for release',
                      'Collection or delivery instructions',
                      'Notify student',
                    ),
                  );
                  if (instructions != null && mounted) {
                    await _update('ready-for-release', {
                      'release_instructions': instructions,
                    });
                  }
                },
          child: const Text('Mark ready for release'),
        ),
      ],
      _ => <Widget>[],
    };
    if (actions.isEmpty) return const SizedBox.shrink();
    return Section('Workflow', [
      Wrap(spacing: 8, runSpacing: 8, children: actions),
      if (_busy) const LinearProgressIndicator(),
    ]);
  }
}

class _ActionDialog extends StatefulWidget {
  const _ActionDialog(this.title, this.field, this.action);
  final String title;
  final String field;
  final String action;

  @override
  State<_ActionDialog> createState() => _ActionDialogState();
}

class _ActionDialogState extends State<_ActionDialog> {
  final _form = GlobalKey<FormState>();
  final _value = TextEditingController();

  @override
  void dispose() {
    _value.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: Text(widget.title),
    content: Form(
      key: _form,
      child: TextFormField(
        controller: _value,
        decoration: InputDecoration(labelText: widget.field),
        validator: requiredText,
        maxLength: 2000,
        maxLines: 3,
      ),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('Cancel'),
      ),
      FilledButton(
        onPressed: () {
          if (_form.currentState!.validate()) {
            Navigator.pop(context, _value.text.trim());
          }
        },
        child: Text(widget.action),
      ),
    ],
  );
}
