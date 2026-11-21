import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:path_provider/path_provider.dart';
import 'package:provider/provider.dart';
import 'package:student_records/config/environment.dart';
import 'package:student_records/main.dart';
import 'package:student_records/models/records.dart';
import 'package:student_records/providers/session.dart';
import 'package:student_records/screens/catalog.dart';
import 'package:student_records/services/records_api.dart';
import 'package:uuid/uuid.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets(
    'Flutter submits a request and shows the release recorded in the Django portal',
    (tester) async {
      const run = String.fromEnvironment('INTEGRATION_RUN');
      expect(
        run,
        isNotEmpty,
        reason:
            'Start the host rehearsal and provide its INTEGRATION_RUN UUID.',
      );
      final api = RecordsApi(apiEnvironment());
      addTearDown(api.close);
      final suffix = const Uuid().v4().substring(0, 12);
      final username = 'android_$suffix';
      final password = 'Test-!Cedar-7824-$suffix';
      final cache = await getTemporaryDirectory();
      final image = File('${cache.path}/integration-proof-$suffix.png');
      final bytes = base64Decode(
        'iVBORw0KGgoAAAANSUhEUgAAAAoAAAAKCAIAAAACUFjqAAAAFklEQVR4nGP8//8/A27AhEeOYeRKAwCl4wMRx3ocVQAAAABJRU5ErkJggg==',
      );
      await image.writeAsBytes(bytes);
      addTearDown(() async {
        if (await image.exists()) {
          await image.delete();
        }
      });

      await api.send(
        'POST',
        'auth/register/',
        anonymous: true,
        body: {
          'username': username,
          'password': password,
          'student_id': 'IT-$suffix',
          'first_name': 'Mobile',
          'last_name': 'Integration',
          'email': '$username@example.test',
          'program': 'Information Technology',
          'year_level': 2,
          'department': 'Computing',
        },
      );
      final session = Session(api);
      await session.storage.clear();
      await session.restore();
      await tester.pumpWidget(
        Provider<PickAttachment>.value(
          value: (id) async =>
              Upload('proof.png', image.path, bytes.length, id),
          child: RecordsApp(session: session),
        ),
      );
      await tester.pumpAndSettle();

      Future<void> waitFor(Finder finder) async {
        final deadline = DateTime.now().add(const Duration(seconds: 30));
        while (finder.evaluate().isEmpty && DateTime.now().isBefore(deadline)) {
          await tester.pump(const Duration(milliseconds: 100));
        }
        expect(finder, findsWidgets);
      }

      Future<void> tap(String label) async {
        final target = find.text(label).last;
        await waitFor(target);
        await tester.ensureVisible(target);
        await tester.tap(target);
        await tester.pumpAndSettle();
      }

      await tester.enterText(find.byType(TextFormField).at(0), username);
      await tester.enterText(find.byType(TextFormField).at(1), password);
      FocusManager.instance.primaryFocus?.unfocus();
      await tester.pumpAndSettle();
      await tap('Sign in');
      await waitFor(find.text('Hello, Mobile Integration'));
      await tap('Request a document');
      await tap('Certificate of Enrollment');
      await tap('Request this document');
      await tester.enterText(
        find.byType(TextFormField).at(1),
        'Integration verification $run',
      );
      FocusManager.instance.primaryFocus?.unfocus();
      await tester.pumpAndSettle();
      await tap('Supporting attachments (0)');
      await tap('Choose file');
      await waitFor(find.text('proof.png'));
      await tap('Use attachments');
      await tap('Submit request');
      await waitFor(find.text('Request submitted'));

      final page = await api.page('requests/', 1);
      final item = RecordRequest(page.rows.single);
      expect(item.number, startsWith('SDR-'));
      final deadline = DateTime.now().add(const Duration(minutes: 2));
      var detail = RecordRequest(await api.object('requests/${item.id}/'));
      while (detail.status != 'released' && DateTime.now().isBefore(deadline)) {
        await tester.pump(const Duration(seconds: 1));
        detail = RecordRequest(await api.object('requests/${item.id}/'));
      }
      expect(detail.status, 'released');
      expect(detail.history.map((entry) => entry['current']), [
        'submitted',
        'under_verification',
        'for_processing',
        'ready_for_release',
        'released',
      ]);
      expect((await api.object('notifications/unread-count/'))['count'], 5);
      await tap('View request');
      await waitFor(find.text('Released'));
      await waitFor(find.text('Collect at window 3.'));
      await session.signOut();
      await tester.pumpAndSettle();
      expect(find.widgetWithText(FilledButton, 'Sign in'), findsOneWidget);
    },
    timeout: const Timeout(Duration(minutes: 5)),
  );
}
