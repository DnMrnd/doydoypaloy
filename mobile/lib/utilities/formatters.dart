import 'package:flutter/material.dart';

String dateLabel(BuildContext context, Object? raw) {
  final date = DateTime.tryParse('$raw')?.toLocal();
  if (date == null) return '—';
  final local = MaterialLocalizations.of(context);
  final time = TimeOfDay.fromDateTime(date);
  return '${local.formatMediumDate(date)} · ${local.formatTimeOfDay(time)}';
}

String? requiredText(String? value) =>
    value == null || value.trim().isEmpty ? 'This field is required.' : null;

String? emailField(String? value) {
  final trimmed = value?.trim() ?? '';
  return RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$').hasMatch(trimmed)
      ? null
      : 'Enter a valid email.';
}

void showFeedback(BuildContext context, Object message) {
  ScaffoldMessenger.of(
    context,
  ).showSnackBar(SnackBar(content: Text('$message')));
}
