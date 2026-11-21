import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/records.dart';

class ApiFailure implements Exception {
  const ApiFailure(this.message, [this.status]);
  final String message;
  final int? status;

  @override
  String toString() => message;
}

class RecordsApi {
  RecordsApi(this.base, {http.Client? client})
    : _client = client ?? http.Client();

  final Uri base;
  final http.Client _client;
  String? token;
  Future<void> Function()? onSessionExpired;

  Future<Object?> send(
    String method,
    String path, {
    Json? body,
    Map<String, String>? query,
    bool anonymous = false,
  }) async {
    final request = http.Request(method, _uri(path, query));
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    final response = await _send(request, anonymous: anonymous);
    return response.bodyBytes.isEmpty
        ? null
        : jsonDecode(utf8.decode(response.bodyBytes));
  }

  Future<Json> object(String path, {Map<String, String>? query}) async =>
      await send('GET', path, query: query) as Json;

  Future<RemotePage> page(
    String path,
    int page, {
    Map<String, String> filters = const {},
  }) async =>
      RemotePage(await object(path, query: {...filters, 'page': '$page'}));

  Future<RecordRequest> submit({
    required int document,
    required int copies,
    required String purpose,
    required String remarks,
    required String key,
    required List<Upload> uploads,
    int? correctedFrom,
  }) async {
    final request = http.MultipartRequest('POST', _uri('requests/'))
      ..fields.addAll({
        'document': '$document',
        'copies': '$copies',
        'purpose': purpose,
        'remarks': remarks,
        'idempotency_key': key,
        'requirement_ids': jsonEncode(
          uploads.map((file) => file.requirementId).toList(),
        ),
        if (correctedFrom != null) 'corrected_from': '$correctedFrom',
      });
    for (final file in uploads) {
      request.files.add(
        await http.MultipartFile.fromPath(
          'files',
          file.path,
          filename: file.name,
        ),
      );
    }
    final response = await _send(request);
    return RecordRequest(jsonDecode(utf8.decode(response.bodyBytes)) as Json);
  }

  Future<List<int>> download(int id) async {
    final request = http.Request('GET', _uri('attachments/$id/'));
    request.headers['Accept'] = '*/*';
    final response = await _send(request);
    return response.bodyBytes;
  }

  Uri _uri(String path, [Map<String, String>? query]) {
    final relative = Uri.parse(path);
    if (relative.hasScheme || relative.hasAuthority || path.startsWith('/')) {
      throw ArgumentError('Use a path relative to the configured API.');
    }
    final uri = base.resolveUri(relative);
    if (!uri.path.startsWith(base.path)) {
      throw ArgumentError('Use a path inside the configured API.');
    }
    return query == null ? uri : uri.replace(queryParameters: query);
  }

  Future<http.Response> _send(
    http.BaseRequest request, {
    bool anonymous = false,
  }) async {
    final credential = anonymous ? null : token;
    request.followRedirects = false;
    request.headers.putIfAbsent('Accept', () => 'application/json');
    if (credential != null) {
      request.headers['Authorization'] = 'Token $credential';
    }

    final http.Response response;
    try {
      response = await _client
          .send(request)
          .then(http.Response.fromStream)
          .timeout(const Duration(seconds: 45));
    } on TimeoutException {
      throw const ApiFailure('The server took too long to respond. Try again.');
    } on http.ClientException {
      throw const ApiFailure(
        'Could not connect. Check your connection and try again.',
      );
    }
    if (response.statusCode >= 200 && response.statusCode < 300) {
      return response;
    }
    if (response.statusCode == 401 &&
        credential != null &&
        credential == token) {
      await onSessionExpired?.call();
    }
    throw ApiFailure(_errorMessage(response), response.statusCode);
  }

  String _errorMessage(http.Response response) {
    final fallback =
        'The server could not complete this action (${response.statusCode}).';
    try {
      final detail = jsonDecode(utf8.decode(response.bodyBytes));
      final parts = _messages(detail).take(6);
      return parts.isEmpty ? fallback : parts.join('\n');
    } on FormatException {
      return fallback;
    }
  }

  Iterable<String> _messages(Object? value) sync* {
    if (value is Map) {
      for (final entry in value.entries) {
        for (final message in _messages(entry.value)) {
          final field = entry.key.toString();
          yield switch (field) {
            'detail' || 'non_field_errors' => message,
            _ => '${field.replaceAll('_', ' ')}: $message',
          };
        }
      }
    } else if (value is List) {
      for (final item in value) {
        yield* _messages(item);
      }
    } else if (value is String) {
      yield value;
    }
  }

  void close() => _client.close();
}
