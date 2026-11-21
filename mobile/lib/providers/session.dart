import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../models/records.dart';
import '../services/records_api.dart';

abstract interface class SessionStorage {
  Future<String?> read();
  Future<void> write(String token);
  Future<void> clear();
}

class SecureSessionStorage implements SessionStorage {
  const SecureSessionStorage();
  static const _storage = FlutterSecureStorage();
  static const _key = 'records_session';

  @override
  Future<String?> read() => _storage.read(key: _key);

  @override
  Future<void> write(String token) => _storage.write(key: _key, value: token);

  @override
  Future<void> clear() => _storage.delete(key: _key);
}

class Session extends ChangeNotifier {
  Session(this.api, {this.storage = const SecureSessionStorage()}) {
    api.onSessionExpired = () => _clear('Your session expired. Sign in again.');
  }

  final RecordsApi api;
  final SessionStorage storage;
  Account? account;
  bool starting = true;
  String? explanation;

  Future<void> restore() async {
    try {
      api.token = await storage.read();
      if (api.token != null) {
        account = Account.fromJson(await api.object('auth/me/'));
      }
    } catch (error) {
      explanation = error is ApiFailure
          ? error.message
          : 'Could not restore the saved session.';
    } finally {
      starting = false;
      notifyListeners();
    }
  }

  Future<void> signIn(String username, String password) async {
    final result =
        await api.send(
              'POST',
              'auth/login/',
              anonymous: true,
              body: {'username': username, 'password': password},
            )
            as Json;
    final token = result['token'] as String;
    await storage.write(token);
    api.token = token;
    account = Account.fromJson(result['user'] as Json);
    explanation = null;
    notifyListeners();
  }

  Future<void> signOut() async {
    try {
      await api.send('POST', 'auth/logout/');
    } on ApiFailure {
      // Clear the device session when the server is offline.
    } finally {
      await _clear();
    }
  }

  Future<void> passwordChanged() => _clear('Password changed. Sign in again.');

  Future<void> _clear([String? message]) async {
    api.token = null;
    account = null;
    explanation = message;
    try {
      await storage.clear();
    } finally {
      notifyListeners();
    }
  }
}
