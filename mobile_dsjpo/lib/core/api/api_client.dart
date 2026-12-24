import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../storage/token_storage.dart';
import 'api_exception.dart';

/// Client HTTP de l'API DSJPO.
///
/// - joint le jeton d'accès s'il existe ;
/// - sur une réponse 401, renouvelle la session une seule fois (même si
///   plusieurs requêtes échouent en même temps) puis rejoue la requête ;
/// - ajoute la monnaie d'affichage choisie (`?currency=`) ;
/// - transforme toute erreur en [ApiException] avec un message en français.
class ApiClient {
  ApiClient({
    required this.baseUrl,
    required this.tokens,
    http.Client? httpClient,
    this.timeout = const Duration(seconds: 20),
  }) : _http = httpClient ?? http.Client();

  final String baseUrl;
  final TokenStorage tokens;
  final Duration timeout;
  final http.Client _http;

  /// Monnaie d'affichage courante (CDF par défaut).
  String Function() currency = () => 'CDF';

  /// Appelé quand la session ne peut plus être renouvelée.
  void Function()? onSessionExpired;

  Future<bool>? _refreshing;

  Future<dynamic> get(String path, {Map<String, String>? query}) =>
      _send('GET', path, query: query);

  Future<dynamic> post(String path, {Object? body, Map<String, String>? query}) =>
      _send('POST', path, body: body, query: query);

  Future<dynamic> patch(String path, {Object? body}) => _send('PATCH', path, body: body);

  Future<dynamic> delete(String path) => _send('DELETE', path);

  /// Envoi d'un formulaire avec fichier (ex. capture d'un paiement).
  Future<dynamic> postMultipart(
    String path, {
    required Map<String, String> fields,
    required String fileField,
    required List<int> bytes,
    required String filename,
  }) =>
      _dispatch(() => http.MultipartRequest('POST', _uri(path, null))
        ..fields.addAll(fields)
        ..files.add(http.MultipartFile.fromBytes(fileField, bytes, filename: filename)));

  Uri _uri(String path, Map<String, String>? query) {
    final params = <String, String>{'currency': currency(), ...?query};
    return Uri.parse('$baseUrl/$path').replace(queryParameters: params);
  }

  Future<dynamic> _send(String method, String path, {Object? body, Map<String, String>? query}) =>
      _dispatch(() {
        final request = http.Request(method, _uri(path, query));
        if (body != null) {
          request.headers['Content-Type'] = 'application/json';
          request.body = jsonEncode(body);
        }
        return request;
      });

  /// `build` recrée la requête : une requête HTTP ne peut être envoyée qu'une fois,
  /// et il faut pouvoir la rejouer après un renouvellement de session.
  Future<dynamic> _dispatch(http.BaseRequest Function() build, {bool retry = true}) async {
    final request = build()
      ..headers['Accept'] = 'application/json'
      ..headers['Accept-Language'] = 'fr';
    final access = await tokens.readAccess();
    if (access != null) request.headers['Authorization'] = 'Bearer $access';

    final http.Response response;
    try {
      response = await http.Response.fromStream(await _http.send(request).timeout(timeout));
    } on TimeoutException {
      throw ApiException.network();
    } on http.ClientException {
      throw ApiException.network();
    } catch (error) {
      // SocketException (mobile/desktop) et erreurs réseau du navigateur.
      if (error is ApiException) rethrow;
      throw ApiException.network();
    }

    if (response.statusCode == 401 && retry && access != null) {
      if (await _refreshSession()) {
        return _dispatch(build, retry: false);
      }
    }
    if (response.statusCode >= 400) {
      throw ApiException.fromResponse(response.statusCode, utf8.decode(response.bodyBytes));
    }
    if (response.statusCode == 204 || response.bodyBytes.isEmpty) return null;
    return jsonDecode(utf8.decode(response.bodyBytes));
  }

  Future<bool> _refreshSession() {
    return _refreshing ??= _doRefresh().whenComplete(() => _refreshing = null);
  }

  Future<bool> _doRefresh() async {
    final refresh = await tokens.readRefresh();
    if (refresh == null) return _expire();
    try {
      final response = await _http
          .post(
            Uri.parse('$baseUrl/auth/token/refresh/'),
            headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
            body: jsonEncode({'refresh': refresh}),
          )
          .timeout(timeout);
      if (response.statusCode != 200) return await _expire();
      final data = jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
      await tokens.save(
        access: data['access'] as String,
        refresh: (data['refresh'] as String?) ?? refresh,
      );
      return true;
    } catch (_) {
      // Pas de réseau : on garde la session, la requête échouera normalement.
      return false;
    }
  }

  Future<bool> _expire() async {
    await tokens.clear();
    onSessionExpired?.call();
    return false;
  }
}
