import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/records.dart';
import '../providers/session.dart';
import '../routing/navigation.dart';
import '../utilities/formatters.dart';
import '../widgets/content.dart';

const _editable = {
  'first_name': 'First name',
  'middle_name': 'Middle name',
  'last_name': 'Last name',
  'email': 'Email',
  'contact_number': 'Contact number',
};

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final session = context.read<Session>();
    return RemoteContent(
      load: () => session.api.object('students/profile/'),
      builder: (context, data, refresh) => [
        Section('Personal information', [
          for (final field in _editable.entries)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(field.value),
              subtitle: Text(
                (data[field.key] as String).isEmpty
                    ? '—'
                    : data[field.key] as String,
              ),
            ),
          OutlinedButton(
            onPressed: () async {
              final changed = await openScreen<bool>(
                context,
                EditProfileScreen(data),
              );
              if (changed == true && context.mounted) refresh();
            },
            child: const Text('Edit profile'),
          ),
        ]),
        Section('Academic information', [
          Text('Student ID: ${data['student_id']}'),
          Text('Program: ${data['program']}'),
          Text('Year level: ${data['year_level']}'),
          Text('Department: ${data['department']}'),
          Text(data['active'] == true ? 'Active account' : 'Inactive account'),
        ]),
        ListTile(
          leading: const Icon(Icons.settings_outlined),
          title: const Text('Settings'),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => openScreen<void>(context, const SettingsScreen()),
        ),
      ],
    );
  }
}

class EditProfileScreen extends StatefulWidget {
  const EditProfileScreen(this.profile, {super.key});
  final Json profile;

  @override
  State<EditProfileScreen> createState() => _EditProfileScreenState();
}

class _EditProfileScreenState extends State<EditProfileScreen> {
  final _form = GlobalKey<FormState>();
  final _values = <String, dynamic>{};
  bool _saving = false;

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    _form.currentState!.save();
    final api = context.read<Session>().api;
    setState(() => _saving = true);
    try {
      await api.send('PATCH', 'students/profile/', body: _values);
      if (mounted) Navigator.pop(context, true);
    } catch (error) {
      if (mounted) showFeedback(context, error);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Edit profile')),
    body: Form(
      key: _form,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          for (final field in _editable.entries)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: TextFormField(
                initialValue: widget.profile[field.key] as String,
                decoration: InputDecoration(labelText: field.value),
                keyboardType: switch (field.key) {
                  'email' => TextInputType.emailAddress,
                  'contact_number' => TextInputType.phone,
                  _ => TextInputType.text,
                },
                validator: switch (field.key) {
                  'email' => emailField,
                  'middle_name' || 'contact_number' => null,
                  _ => requiredText,
                },
                onSaved: (value) => _values[field.key] = value?.trim() ?? '',
              ),
            ),
          FilledButton(
            onPressed: _saving ? null : _save,
            child: Text(_saving ? 'Saving…' : 'Save profile'),
          ),
        ],
      ),
    ),
  );
}

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  bool _busy = false;

  Future<void> _signOut() async {
    final session = context.read<Session>();
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Sign out?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Sign out'),
          ),
        ],
      ),
    );
    if (!mounted || confirmed != true) return;
    setState(() => _busy = true);
    try {
      await session.signOut();
    } catch (error) {
      if (mounted) showFeedback(context, error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Settings')),
    body: ListView(
      padding: const EdgeInsets.all(16),
      children: [
        ListTile(
          leading: const Icon(Icons.lock_outline),
          title: const Text('Change password'),
          onTap: _busy
              ? null
              : () => openScreen<void>(context, const ChangePasswordScreen()),
        ),
        ListTile(
          leading: const Icon(Icons.logout),
          title: Text(_busy ? 'Signing out…' : 'Sign out'),
          onTap: _busy ? null : _signOut,
        ),
      ],
    ),
  );
}

class ChangePasswordScreen extends StatefulWidget {
  const ChangePasswordScreen({super.key});

  @override
  State<ChangePasswordScreen> createState() => _ChangePasswordScreenState();
}

class _ChangePasswordScreenState extends State<ChangePasswordScreen> {
  final _form = GlobalKey<FormState>();
  final _current = TextEditingController();
  final _new = TextEditingController();
  bool _busy = false;

  @override
  void dispose() {
    _current.dispose();
    _new.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    final session = context.read<Session>();
    setState(() => _busy = true);
    try {
      await session.api.send(
        'POST',
        'auth/change-password/',
        body: {'current_password': _current.text, 'password': _new.text},
      );
      await session.passwordChanged();
    } catch (error) {
      if (mounted) showFeedback(context, error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Change password')),
    body: Form(
      key: _form,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextFormField(
            controller: _current,
            obscureText: true,
            decoration: const InputDecoration(labelText: 'Current password'),
            validator: requiredText,
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _new,
            obscureText: true,
            decoration: const InputDecoration(labelText: 'New password'),
            validator: (value) => (value?.length ?? 0) < 8
                ? 'Enter at least 8 characters.'
                : null,
          ),
          const SizedBox(height: 12),
          TextFormField(
            obscureText: true,
            decoration: const InputDecoration(labelText: 'Confirm password'),
            validator: (value) =>
                value != _new.text ? 'Passwords must match.' : null,
          ),
          const SizedBox(height: 12),
          FilledButton(
            onPressed: _busy ? null : _save,
            child: Text(_busy ? 'Saving…' : 'Save password'),
          ),
        ],
      ),
    ),
  );
}
