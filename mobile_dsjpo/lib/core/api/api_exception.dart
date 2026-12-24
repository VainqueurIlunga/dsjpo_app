import 'dart:convert';

/// Erreur renvoyée par l'API (messages en français fournis par le serveur).
class ApiException implements Exception {
  ApiException(this.message, {this.statusCode, this.fieldErrors = const {}});

  factory ApiException.network() => ApiException(
        'Impossible de joindre DSJPO. Vérifiez votre connexion Internet.',
      );

  /// Lit les formats d'erreur de Django REST Framework :
  /// `{"detail": "…"}` ou `{"champ": ["message", …], …}`.
  factory ApiException.fromResponse(int statusCode, String body) {
    final fields = <String, List<String>>{};
    String? detail;
    try {
      final data = jsonDecode(body);
      if (data is Map<String, dynamic>) {
        for (final entry in data.entries) {
          final messages = _messages(entry.value);
          if (entry.key == 'detail' || entry.key == 'non_field_errors') {
            detail ??= messages.join('\n');
          } else if (messages.isNotEmpty) {
            fields[entry.key] = messages;
          }
        }
      } else if (data is List) {
        detail = _messages(data).join('\n');
      }
    } on FormatException {
      // Réponse non JSON (erreur serveur) : message générique ci-dessous.
    }
    final message = detail ??
        (fields.isNotEmpty
            ? fields.values.expand((m) => m).join('\n')
            : _defaultMessage(statusCode));
    return ApiException(message, statusCode: statusCode, fieldErrors: fields);
  }

  final String message;
  final int? statusCode;
  final Map<String, List<String>> fieldErrors;

  bool get isUnauthorized => statusCode == 401;
  bool get isNotFound => statusCode == 404;

  String? fieldError(String field) => fieldErrors[field]?.join('\n');

  static List<String> _messages(Object? value) {
    if (value == null) return const [];
    if (value is String) return [value];
    if (value is List) return value.expand(_messages).toList();
    if (value is Map) return value.values.expand(_messages).toList();
    return [value.toString()];
  }

  static String _defaultMessage(int statusCode) => switch (statusCode) {
        401 => 'Votre session a expiré. Reconnectez-vous.',
        403 => 'Action non autorisée.',
        404 => 'Élément introuvable.',
        429 => 'Trop de tentatives. Réessayez dans une minute.',
        >= 500 => 'Le service DSJPO rencontre un problème. Réessayez plus tard.',
        _ => 'Une erreur est survenue.',
      };

  @override
  String toString() => message;
}
