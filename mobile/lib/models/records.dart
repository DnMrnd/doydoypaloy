typedef Json = Map<String, dynamic>;

List<Json> jsonRows(Object? value) => (value as List? ?? []).cast<Json>();

class Account {
  const Account(this.username, this.role, this.name);

  factory Account.fromJson(Json data) {
    final name = [
      data['first_name'],
      data['last_name'],
    ].whereType<String>().where((part) => part.isNotEmpty).join(' ');
    return Account(data['username'] as String, data['role'] as String, name);
  }

  final String username;
  final String role;
  final String name;
  bool get isStudent => role == 'student';
  String get displayName => name.isEmpty ? username : name;
}

class CatalogDocument {
  CatalogDocument(this.data);

  final Json data;
  int get id => data['id'] as int;
  String get name => data['name'] as String;
  int get maxCopies => data['max_copies'] as int;
  List<Json> get requirements => jsonRows(data['requirements']);
}

class RecordRequest {
  RecordRequest(this.data);

  final Json data;
  int get id => data['id'] as int;
  int get documentId => data['document'] as int;
  String get number => data['request_number'] as String;
  String get document => data['document_name'] as String;
  String get status => data['status'] as String;
  String get label => data['status_label'] as String;
  String get releaseInstructions => data['release_instructions'] as String;
  List<Json> get attachments => jsonRows(data['attachments']);
  List<Json> get history => jsonRows(data['history']);
}

class RemotePage {
  RemotePage(Json data)
    : rows = jsonRows(data['results']),
      hasNext = data['next'] != null;

  final List<Json> rows;
  final bool hasNext;
}

class Upload {
  const Upload(this.name, this.path, this.bytes, [this.requirementId]);
  final String name;
  final String path;
  final int bytes;
  final int? requirementId;
}

const statusLabels = {
  'submitted': 'Submitted',
  'under_verification': 'Under Verification',
  'for_processing': 'For Processing',
  'ready_for_release': 'Ready for Release',
  'released': 'Released',
  'rejected': 'Rejected',
};
