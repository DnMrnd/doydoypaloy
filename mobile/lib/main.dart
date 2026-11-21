import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'config/environment.dart';
import 'providers/session.dart';
import 'screens/authentication.dart';
import 'screens/dashboard.dart';
import 'services/records_api.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    final session = Session(RecordsApi(apiEnvironment()));
    runApp(RecordsApp(session: session));
    session.restore();
  } on FormatException catch (error) {
    runApp(
      MaterialApp(
        home: Scaffold(
          body: SafeArea(child: Center(child: Text(error.message))),
        ),
      ),
    );
  }
}

class RecordsApp extends StatelessWidget {
  const RecordsApp({super.key, required this.session});
  final Session session;

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider.value(
    value: session,
    child: Consumer<Session>(
      builder: (context, session, _) {
        final account = session.account;
        const blue = Color(0xFF184987);
        const line = Color(0xFFD5E0EE);
        final theme = ThemeData(
          colorScheme: ColorScheme.fromSeed(seedColor: blue),
          scaffoldBackgroundColor: const Color(0xFFF3F6FB),
          appBarTheme: const AppBarTheme(backgroundColor: Color(0xFFF3F6FB)),
          cardTheme: CardThemeData(
            color: Colors.white,
            elevation: 0,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(16),
              side: const BorderSide(color: line),
            ),
          ),
          inputDecorationTheme: InputDecorationTheme(
            filled: true,
            fillColor: Colors.white,
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
            enabledBorder: OutlineInputBorder(
              borderRadius: BorderRadius.circular(12),
              borderSide: const BorderSide(color: line),
            ),
          ),
        );
        return MaterialApp(
          key: ValueKey(account?.username),
          debugShowCheckedModeBanner: false,
          title: 'University Records',
          theme: theme,
          home: session.starting
              ? const Scaffold(body: Center(child: CircularProgressIndicator()))
              : account == null
              ? const LoginScreen()
              : DashboardScreen(account: account),
        );
      },
    ),
  );
}
