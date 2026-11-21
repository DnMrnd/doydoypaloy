import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/session.dart';
import '../routing/navigation.dart';
import '../utilities/formatters.dart';
import '../widgets/content.dart';
import 'request_detail.dart';

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key, required this.changed});
  final VoidCallback changed;

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  int _revision = 0;
  bool _busy = false;

  Future<void> _readAll() async {
    final api = context.read<Session>().api;
    setState(() => _busy = true);
    try {
      await api.send('POST', 'notifications/read-all/');
      if (!mounted) return;
      widget.changed();
      setState(() => _revision++);
    } catch (error) {
      if (mounted) showFeedback(context, error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Column(
      children: [
        Align(
          alignment: Alignment.centerRight,
          child: TextButton(
            onPressed: _busy ? null : _readAll,
            child: const Text('Mark all as read'),
          ),
        ),
        Expanded(
          child: PagedRecords(
            key: ValueKey(_revision),
            load: (page) async {
              final result = await api.page('notifications/', page);
              if (mounted && page == 1) widget.changed();
              return result;
            },
            empty: 'You have no notifications.',
            builder: (context, row, refresh) {
              final unread = row['read_at'] == null;
              return Card(
                child: ListTile(
                  leading: Icon(
                    unread
                        ? Icons.notifications_active
                        : Icons.notifications_none,
                  ),
                  title: Text(row['title'] as String),
                  subtitle: Text(
                    "${row['message']}\n${dateLabel(context, row['created_at'])}",
                  ),
                  onTap: () async {
                    try {
                      if (unread) {
                        await api.send(
                          'PATCH',
                          "notifications/${row['id']}/read/",
                        );
                      }
                      if (!context.mounted) return;
                      await openScreen<void>(
                        context,
                        RequestDetailScreen(row['request'] as int),
                      );
                      if (context.mounted) refresh();
                    } catch (error) {
                      if (context.mounted) showFeedback(context, error);
                    }
                  },
                ),
              );
            },
          ),
        ),
      ],
    );
  }
}
