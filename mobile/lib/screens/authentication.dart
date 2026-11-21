import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/session.dart';
import '../routing/navigation.dart';
import '../utilities/formatters.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _form = GlobalKey<FormState>();
  final _username = TextEditingController();
  final _password = TextEditingController();
  bool _pending = false;
  String? _error;

  @override
  void dispose() {
    _username.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _signIn() async {
    if (!_form.currentState!.validate()) return;
    final session = context.read<Session>();
    setState(() {
      _pending = true;
      _error = null;
    });
    try {
      await session.signIn(_username.text.trim(), _password.text);
    } catch (error) {
      if (mounted) setState(() => _error = '$error');
    } finally {
      if (mounted) setState(() => _pending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = context.watch<Session>();
    final notice = _error ?? session.explanation;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 430),
              child: Form(
                key: _form,
                child: AutofillGroup(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Align(
                        alignment: Alignment.centerLeft,
                        child: DecoratedBox(
                          decoration: BoxDecoration(
                            color: Theme.of(
                              context,
                            ).colorScheme.primaryContainer,
                            borderRadius: BorderRadius.circular(16),
                          ),
                          child: const Padding(
                            padding: EdgeInsets.all(14),
                            child: Icon(Icons.school_outlined, size: 32),
                          ),
                        ),
                      ),
                      const SizedBox(height: 20),
                      Text(
                        'University Records',
                        style: Theme.of(context).textTheme.headlineMedium,
                      ),
                      const SizedBox(height: 8),
                      const Text(
                        'Sign in to request and track academic documents.',
                      ),
                      const SizedBox(height: 24),
                      TextFormField(
                        controller: _username,
                        autofillHints: const [AutofillHints.username],
                        decoration: const InputDecoration(
                          labelText: 'Username',
                        ),
                        validator: requiredText,
                        textInputAction: TextInputAction.next,
                      ),
                      const SizedBox(height: 12),
                      TextFormField(
                        controller: _password,
                        obscureText: true,
                        autofillHints: const [AutofillHints.password],
                        decoration: const InputDecoration(
                          labelText: 'Password',
                        ),
                        validator: requiredText,
                        onFieldSubmitted: (_) {
                          if (!_pending) _signIn();
                        },
                      ),
                      if (notice != null)
                        Padding(
                          padding: const EdgeInsets.only(top: 12),
                          child: Text(
                            notice,
                            style: TextStyle(
                              color: Theme.of(context).colorScheme.error,
                            ),
                          ),
                        ),
                      const SizedBox(height: 16),
                      FilledButton(
                        onPressed: _pending ? null : _signIn,
                        child: Text(_pending ? 'Signing in…' : 'Sign in'),
                      ),
                      TextButton(
                        onPressed: _pending
                            ? null
                            : () async {
                                final username = await openScreen<String>(
                                  context,
                                  const RegistrationScreen(),
                                );
                                if (!mounted || username == null) return;
                                _username.text = username;
                                setState(() => _error = null);
                                if (context.mounted) {
                                  showFeedback(
                                    context,
                                    'Account created. Sign in to continue.',
                                  );
                                }
                              },
                        child: const Text('Create student account'),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class RegistrationScreen extends StatefulWidget {
  const RegistrationScreen({super.key});

  @override
  State<RegistrationScreen> createState() => _RegistrationScreenState();
}

class _RegistrationScreenState extends State<RegistrationScreen> {
  final _form = GlobalKey<FormState>();
  final _values = <String, String>{};
  bool _pending = false;
  String? _error;
  static const _fields = {
    'username': 'Username',
    'password': 'Password',
    'student_id': 'Student ID',
    'first_name': 'First name',
    'middle_name': 'Middle name',
    'last_name': 'Last name',
    'email': 'Email',
    'contact_number': 'Contact number',
    'program': 'Program',
    'year_level': 'Year level',
    'department': 'Department or college',
  };

  Future<void> _register() async {
    if (!_form.currentState!.validate()) return;
    _form.currentState!.save();
    final api = context.read<Session>().api;
    setState(() {
      _pending = true;
      _error = null;
    });
    try {
      await api.send(
        'POST',
        'auth/register/',
        anonymous: true,
        body: <String, dynamic>{
          ..._values,
          'year_level': int.parse(_values['year_level']!),
        },
      );
      if (mounted) Navigator.pop(context, _values['username']);
    } catch (error) {
      if (mounted) setState(() => _error = '$error');
    } finally {
      if (mounted) setState(() => _pending = false);
    }
  }

  String? _validate(String key, String? value) {
    if (key == 'middle_name' || key == 'contact_number') return null;
    if (key == 'email') return emailField(value);
    if (key == 'year_level') {
      final year = int.tryParse(value?.trim() ?? '');
      return year == null || year < 1 || year > 10
          ? 'Enter a year level from 1 to 10.'
          : null;
    }
    if (key == 'password' && (value?.length ?? 0) < 8) {
      return 'Enter at least 8 characters.';
    }
    return requiredText(value);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Student registration')),
    body: SafeArea(
      child: Form(
        key: _form,
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            for (final field in _fields.entries)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: TextFormField(
                  decoration: InputDecoration(labelText: field.value),
                  obscureText: field.key == 'password',
                  keyboardType: switch (field.key) {
                    'year_level' => TextInputType.number,
                    'email' => TextInputType.emailAddress,
                    'contact_number' => TextInputType.phone,
                    _ => TextInputType.text,
                  },
                  validator: (value) => _validate(field.key, value),
                  onSaved: (value) =>
                      _values[field.key] = field.key == 'password'
                      ? value ?? ''
                      : value?.trim() ?? '',
                ),
              ),
            if (_error != null)
              Text(
                _error!,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            FilledButton(
              onPressed: _pending ? null : _register,
              child: Text(_pending ? 'Creating account…' : 'Create account'),
            ),
          ],
        ),
      ),
    ),
  );
}
