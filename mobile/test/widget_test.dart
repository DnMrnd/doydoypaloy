import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:student_records/main.dart';
import 'package:student_records/models/records.dart';
import 'package:student_records/providers/session.dart';
import 'package:student_records/screens/catalog.dart';
import 'package:student_records/services/records_api.dart';

class MemorySession implements SessionStorage {
  String? token;

  @override
  Future<String?> read() async => token;

  @override
  Future<void> write(String token) async => this.token = token;

  @override
  Future<void> clear() async => token = null;
}

RecordsApi makeApi(Future<http.Response> Function(http.Request) handle) =>
    RecordsApi(
      Uri.parse('https://university.example/api/'),
      client: MockClient(handle),
    );

http.Response jsonResponse(Object data, [int code = 200]) => http.Response(
  jsonEncode(data),
  code,
  headers: {'Content-Type': 'application/json'},
);

void main() {
  testWidgets('registration submits valid profile data to the API', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(800, 1600));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final api = makeApi((request) async {
      expect(request.url.path, '/api/auth/register/');
      expect(request.method, 'POST');
      final body = jsonDecode(request.body) as Json;
      expect(body['student_id'], 'S00041');
      expect(body['year_level'], 2);
      expect(body['email'], 'maria@example.test');
      return jsonResponse({'username': 'maria_demo'}, 201);
    });
    final session = Session(api, storage: MemorySession());
    await session.restore();
    await tester.pumpWidget(RecordsApp(session: session));
    await tester.tap(find.text('Create student account'));
    await tester.pumpAndSettle();
    final fields = find.byType(TextFormField);
    final values = [
      'maria_demo',
      'Example-!Strong-9472',
      'S00041',
      'Maria',
      '',
      'Cruz',
      'maria@example.test',
      '',
      'Information Technology',
      '2',
      'Computing',
    ];
    for (var index = 0; index < values.length; index++) {
      if (values[index].isNotEmpty) {
        await tester.enterText(fields.at(index), values[index]);
      }
    }
    await tester.tap(find.widgetWithText(FilledButton, 'Create account'));
    await tester.pumpAndSettle();
    expect(find.text('Account created. Sign in to continue.'), findsOneWidget);
    expect(find.text('maria_demo'), findsOneWidget);
  });

  testWidgets('validates sign in and opens student registration', (
    tester,
  ) async {
    final session = Session(
      makeApi((_) async => jsonResponse({})),
      storage: MemorySession(),
    );
    await session.restore();
    await tester.pumpWidget(RecordsApp(session: session));
    await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.pumpAndSettle();
    expect(find.text('This field is required.'), findsNWidgets(2));
    await tester.tap(find.text('Create student account'));
    await tester.pumpAndSettle();
    expect(find.text('Student registration'), findsOneWidget);
    expect(find.text('Student ID'), findsOneWidget);
  });

  testWidgets(
    'displays server login errors and opens the authenticated dashboard',
    (tester) async {
      var rejected = true;
      final store = MemorySession();
      final api = makeApi((request) async {
        if (request.url.path.endsWith('auth/login/')) {
          expect(jsonDecode(request.body)['username'], 'student_one');
          if (rejected) {
            return jsonResponse({
              'detail': 'Invalid username or password.',
            }, 403);
          }
          return jsonResponse({
            'token': 'test-access-token',
            'user': {
              'username': 'student_one',
              'role': 'student',
              'first_name': 'Maria',
            },
          });
        }
        expect(request.headers['authorization'], 'Token test-access-token');
        if (request.url.path.endsWith('unread-count/')) {
          return jsonResponse({'count': 2});
        }
        return jsonResponse({'results': [], 'next': null});
      });
      final session = Session(api, storage: store);
      await session.restore();
      await tester.pumpWidget(RecordsApp(session: session));
      await tester.enterText(find.byType(TextFormField).at(0), 'student_one');
      await tester.enterText(find.byType(TextFormField).at(1), 'test-password');
      await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
      await tester.pumpAndSettle();
      expect(find.text('Invalid username or password.'), findsOneWidget);
      rejected = false;
      await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
      await tester.pumpAndSettle();
      expect(find.text('Hello, Maria'), findsOneWidget);
      expect(find.text('2 unread notifications'), findsOneWidget);
      expect(store.token, 'test-access-token');
      await tester.tap(find.byIcon(Icons.notifications_none).last);
      await tester.pumpAndSettle();
      expect(find.text('You have no notifications.'), findsOneWidget);
    },
  );

  testWidgets('attachment selection records the file and allows removal', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: AttachmentPickerScreen(
          [
            {'id': 4, 'name': 'School ID', 'attachment_required': true},
          ],
          const [],
          pick: (requirement) async {
            expect(requirement, 4);
            return Upload(
              'school-id.png',
              '/test/school-id.png',
              1024,
              requirement,
            );
          },
        ),
      ),
    );
    await tester.tap(find.text('Choose file'));
    await tester.pumpAndSettle();
    expect(find.text('school-id.png'), findsOneWidget);
    await tester.tap(find.byTooltip('Remove school-id.png'));
    await tester.pumpAndSettle();
    expect(find.text('school-id.png'), findsNothing);
  });

  test('401 clears a saved session and errors remain readable', () async {
    final storage = MemorySession()..token = 'expired';
    final api = makeApi(
      (_) async => jsonResponse({'detail': 'Expired token.'}, 401),
    );
    final session = Session(api, storage: storage);
    await session.restore();
    expect(session.account, isNull);
    expect(api.token, isNull);
    expect(storage.token, isNull);
    expect(session.explanation, contains('Expired'));
  });

  test(
    'network errors use a readable message and reject external URLs',
    () async {
      final api = makeApi((_) async => throw http.ClientException('offline'));
      await expectLater(
        api.object('requests/'),
        throwsA(
          isA<ApiFailure>().having(
            (error) => error.message,
            'message',
            contains('Could not connect'),
          ),
        ),
      );
      await expectLater(
        api.object('https://elsewhere.example/requests/'),
        throwsArgumentError,
      );
    },
  );
}
