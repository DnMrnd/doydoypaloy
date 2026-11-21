import 'package:flutter/foundation.dart';

Uri apiEnvironment() {
  const configured = String.fromEnvironment('API_URL');
  final value = configured.isEmpty && !kReleaseMode
      ? 'http://10.0.2.2:8000/api/'
      : configured;
  final uri = Uri.tryParse(value);
  if (uri == null ||
      !uri.hasAuthority ||
      uri.userInfo.isNotEmpty ||
      uri.hasQuery ||
      uri.hasFragment ||
      (uri.scheme != 'https' && (kReleaseMode || uri.scheme != 'http')) ||
      !uri.path.endsWith('/api/')) {
    throw const FormatException(
      'Set API_URL to the university HTTPS API ending in /api/.',
    );
  }
  return uri;
}
