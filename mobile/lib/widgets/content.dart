import 'package:flutter/material.dart';

import '../models/records.dart';

class RemoteContent<T> extends StatefulWidget {
  const RemoteContent({super.key, required this.load, required this.builder});
  final Future<T> Function() load;
  final List<Widget> Function(BuildContext, T, VoidCallback) builder;

  @override
  State<RemoteContent<T>> createState() => _RemoteContentState<T>();
}

class _RemoteContentState<T> extends State<RemoteContent<T>> {
  late Future<T> _result = widget.load();

  Future<void> _refresh() async {
    final result = widget.load();
    setState(() => _result = result);
    try {
      await result;
    } catch (_) {
      // The FutureBuilder displays the error.
    }
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<T>(
    future: _result,
    builder: (context, snapshot) {
      if (snapshot.connectionState == ConnectionState.waiting &&
          !snapshot.hasData) {
        return const Center(child: CircularProgressIndicator());
      }
      if (snapshot.hasError) {
        return RetryMessage(
          message: snapshot.error.toString(),
          retry: _refresh,
        );
      }
      final data = snapshot.data;
      if (data == null) return const SizedBox.shrink();
      return RefreshIndicator(
        onRefresh: _refresh,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(16),
          children: widget.builder(context, data, _refresh),
        ),
      );
    },
  );
}

class PagedRecords extends StatefulWidget {
  const PagedRecords({
    super.key,
    required this.load,
    required this.builder,
    required this.empty,
  });
  final Future<RemotePage> Function(int page) load;
  final Widget Function(BuildContext, Json, VoidCallback) builder;
  final String empty;

  @override
  State<PagedRecords> createState() => _PagedRecordsState();
}

class _PagedRecordsState extends State<PagedRecords> {
  final _records = <Json>[];
  int _next = 1;
  int _revision = 0;
  bool _hasNext = true;
  bool _loading = true;
  Object? _error;

  @override
  void initState() {
    super.initState();
    _fetch(reset: true);
  }

  Future<void> _fetch({bool reset = false}) async {
    final revision = ++_revision;
    setState(() {
      if (reset) {
        _next = 1;
        _records.clear();
        _hasNext = true;
      }
      _loading = true;
      _error = null;
    });
    try {
      final page = await widget.load(_next);
      if (!mounted || revision != _revision) return;
      setState(() {
        _records.addAll(page.rows);
        _next++;
        _hasNext = page.hasNext;
      });
    } catch (error) {
      if (mounted && revision == _revision) setState(() => _error = error);
    } finally {
      if (mounted && revision == _revision) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading && _records.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null && _records.isEmpty) {
      return RetryMessage(message: '$_error', retry: () => _fetch(reset: true));
    }
    return RefreshIndicator(
      onRefresh: () => _fetch(reset: true),
      child: ListView.builder(
        padding: const EdgeInsets.all(16),
        physics: const AlwaysScrollableScrollPhysics(),
        itemCount: _records.length + 1,
        itemBuilder: (context, index) {
          if (index < _records.length) {
            return widget.builder(
              context,
              _records[index],
              () => _fetch(reset: true),
            );
          }
          if (_records.isEmpty) return EmptyMessage(widget.empty);
          if (_loading) return const Center(child: CircularProgressIndicator());
          if (_hasNext) {
            return TextButton(
              onPressed: _fetch,
              child: Text(_error == null ? 'Load more' : 'Retry loading more'),
            );
          }
          return const SizedBox(height: 8);
        },
      ),
    );
  }
}

class EmptyMessage extends StatelessWidget {
  const EmptyMessage(this.text, {super.key});
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 32),
    child: Center(child: Text(text, textAlign: TextAlign.center)),
  );
}

class RetryMessage extends StatelessWidget {
  const RetryMessage({super.key, required this.message, required this.retry});
  final String message;
  final VoidCallback retry;

  @override
  Widget build(BuildContext context) => Center(
    child: Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.cloud_off_outlined, size: 36),
          const SizedBox(height: 12),
          Text(message, textAlign: TextAlign.center),
          const SizedBox(height: 12),
          OutlinedButton(onPressed: retry, child: const Text('Try again')),
        ],
      ),
    ),
  );
}

class Section extends StatelessWidget {
  const Section(this.title, this.children, {super.key});
  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Card(
    margin: const EdgeInsets.only(bottom: 12),
    child: Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 8),
          ...children,
        ],
      ),
    ),
  );
}

class StatusBadge extends StatelessWidget {
  const StatusBadge(this.status, this.label, {super.key});
  final String status;
  final String label;

  @override
  Widget build(BuildContext context) {
    final (background, foreground) = switch (status) {
      'released' ||
      'ready_for_release' => (const Color(0xFFDAF5E8), const Color(0xFF14563C)),
      'rejected' => (const Color(0xFFFDE6E6), const Color(0xFF8D2525)),
      'under_verification' => (
        const Color(0xFFFFEFCB),
        const Color(0xFF674A00),
      ),
      _ => (const Color(0xFFE3EDFB), const Color(0xFF204C82)),
    };
    return DecoratedBox(
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(30),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 5),
        child: Text(
          label,
          style: TextStyle(
            color: foreground,
            fontWeight: FontWeight.w700,
            fontSize: 12,
          ),
        ),
      ),
    );
  }
}

class RecordCard extends StatelessWidget {
  const RecordCard(this.item, {super.key, required this.open});
  final RecordRequest item;
  final VoidCallback open;

  @override
  Widget build(BuildContext context) => Card(
    margin: const EdgeInsets.only(bottom: 10),
    child: ListTile(
      onTap: open,
      leading: const Icon(Icons.description_outlined),
      title: Text(item.document),
      subtitle: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(item.number),
          const SizedBox(height: 5),
          StatusBadge(item.status, item.label),
        ],
      ),
      trailing: const Icon(Icons.chevron_right),
    ),
  );
}
