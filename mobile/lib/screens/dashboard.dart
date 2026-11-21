import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/records.dart';
import '../providers/session.dart';
import '../routing/navigation.dart';
import '../widgets/content.dart';
import 'catalog.dart';
import 'notifications.dart';
import 'profile.dart';
import 'request_detail.dart';

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key, required this.account});
  final Account account;

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  int _selected = 0;
  int _unread = 0;

  @override
  void initState() {
    super.initState();
    _readUnreadCount();
  }

  Future<void> _readUnreadCount() async {
    if (!widget.account.isStudent) return;
    final api = context.read<Session>().api;
    try {
      final data = await api.object('notifications/unread-count/');
      if (mounted) setState(() => _unread = data['count'] as int);
    } catch (_) {
      // The notifications screen can retry independently.
    }
  }

  void _select(int index) {
    setState(() => _selected = index);
    _readUnreadCount();
  }

  @override
  Widget build(BuildContext context) {
    final student = widget.account.isStudent;
    final destinations = student
        ? <(String, IconData, Widget)>[
            ('Home', Icons.home_outlined, StudentHome(widget.account, _select)),
            ('Catalog', Icons.library_books_outlined, const CatalogScreen()),
            ('My requests', Icons.list_alt_outlined, const RequestListScreen()),
            (
              'Notifications',
              Icons.notifications_none,
              NotificationsScreen(changed: _readUnreadCount),
            ),
            ('Profile', Icons.person_outline, const ProfileScreen()),
          ]
        : <(String, IconData, Widget)>[
            ('Dashboard', Icons.dashboard_outlined, StaffHome(widget.account)),
            (
              'Assigned',
              Icons.assignment_ind_outlined,
              const RequestListScreen(assigned: true),
            ),
            ('Queue', Icons.list_alt_outlined, const RequestListScreen()),
          ];
    return Scaffold(
      appBar: AppBar(
        title: Text(
          _selected == 0 ? 'University Records' : destinations[_selected].$1,
        ),
        actions: [
          if (!student)
            IconButton(
              tooltip: 'Settings',
              icon: const Icon(Icons.settings_outlined),
              onPressed: () =>
                  openScreen<void>(context, const SettingsScreen()),
            ),
        ],
      ),
      body: SafeArea(child: destinations[_selected].$3),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selected,
        onDestinationSelected: _select,
        labelBehavior: NavigationDestinationLabelBehavior.onlyShowSelected,
        destinations: [
          for (final (name, icon, _) in destinations)
            NavigationDestination(
              label: name,
              icon: name == 'Notifications' && _unread > 0
                  ? Badge(label: Text('$_unread'), child: Icon(icon))
                  : Icon(icon),
            ),
        ],
      ),
    );
  }
}

class StudentHome extends StatelessWidget {
  const StudentHome(this.account, this.select, {super.key});
  final Account account;
  final ValueChanged<int> select;

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return RemoteContent(
      load: () async {
        final results = await Future.wait([
          api.object('requests/'),
          api.object('notifications/unread-count/'),
        ]);
        return (results[0], results[1]['count'] as int);
      },
      builder: (context, result, refresh) {
        final (data, unread) = result;
        final recent = jsonRows(data['results']).take(4);
        return [
          Text(
            'Hello, ${account.displayName}',
            style: Theme.of(context).textTheme.headlineSmall,
          ),
          const SizedBox(height: 12),
          Section('Document services', [
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.post_add),
              title: const Text('Request a document'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => select(1),
            ),
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.notifications_none),
              title: Text('$unread unread notifications'),
              onTap: () => select(3),
            ),
          ]),
          Text(
            'Recent requests',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: 8),
          if (recent.isEmpty) const EmptyMessage('You have no requests yet.'),
          for (final row in recent)
            RecordCard(
              RecordRequest(row),
              open: () async {
                await openScreen<void>(
                  context,
                  RequestDetailScreen(row['id'] as int),
                );
                if (context.mounted) refresh();
              },
            ),
          if (recent.isNotEmpty)
            TextButton(
              onPressed: () => select(2),
              child: const Text('View all requests'),
            ),
        ];
      },
    );
  }
}

class StaffHome extends StatelessWidget {
  const StaffHome(this.account, {super.key});
  final Account account;

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return RemoteContent(
      load: () => api.object(
        account.role == 'admin' ? 'dashboard/admin/' : 'dashboard/records/',
      ),
      builder: (context, data, refresh) {
        final statuses = data['statuses'] as Json;
        return [
          Text(
            'Records Office dashboard',
            style: Theme.of(context).textTheme.headlineSmall,
          ),
          const SizedBox(height: 12),
          Section('Workload', [
            Text('Total visible requests: ${data['total']}'),
            Text('Assigned to you: ${data['assigned']}'),
            for (final entry in statusLabels.entries)
              Text('${entry.value}: ${statuses[entry.key]}'),
          ]),
          Text(
            'Recently updated',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: 8),
          if (jsonRows(data['recent']).isEmpty)
            const EmptyMessage('No visible requests yet.'),
          for (final row in jsonRows(data['recent']))
            RecordCard(
              RecordRequest(row),
              open: () async {
                await openScreen<void>(
                  context,
                  RequestDetailScreen(row['id'] as int),
                );
                if (context.mounted) refresh();
              },
            ),
        ];
      },
    );
  }
}

class RequestListScreen extends StatefulWidget {
  const RequestListScreen({super.key, this.assigned = false});
  final bool assigned;

  @override
  State<RequestListScreen> createState() => _RequestListScreenState();
}

class _RequestListScreenState extends State<RequestListScreen> {
  String _status = '';
  String _query = '';

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
          child: TextField(
            decoration: const InputDecoration(
              labelText: 'Search requests',
              prefixIcon: Icon(Icons.search),
            ),
            textInputAction: TextInputAction.search,
            onSubmitted: (value) => setState(() => _query = value.trim()),
          ),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
          child: DropdownButtonFormField<String>(
            initialValue: _status,
            decoration: const InputDecoration(labelText: 'Status'),
            items: [
              const DropdownMenuItem(value: '', child: Text('All statuses')),
              for (final entry in statusLabels.entries)
                DropdownMenuItem(value: entry.key, child: Text(entry.value)),
            ],
            onChanged: (value) => setState(() => _status = value ?? ''),
          ),
        ),
        Expanded(
          child: PagedRecords(
            key: ValueKey((widget.assigned, _status, _query)),
            empty: 'No requests match this view.',
            load: (page) => api.page(
              'requests/',
              page,
              filters: {
                'status': _status,
                'q': _query,
                if (widget.assigned) 'mine': '1',
              },
            ),
            builder: (context, row, refresh) => RecordCard(
              RecordRequest(row),
              open: () async {
                await openScreen<void>(
                  context,
                  RequestDetailScreen(row['id'] as int),
                );
                if (context.mounted) refresh();
              },
            ),
          ),
        ),
      ],
    );
  }
}
