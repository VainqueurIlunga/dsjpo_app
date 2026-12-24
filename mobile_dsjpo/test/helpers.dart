import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:intl/intl.dart';
import 'package:mobile_dsjpo/core/api/api_client.dart';
import 'package:mobile_dsjpo/core/storage/token_storage.dart';

/// Réponses réelles capturées depuis l'API de développement (test/fixtures).
String fixture(String name) => File('test/fixtures/$name.json').readAsStringSync();

dynamic fixtureJson(String name) => jsonDecode(fixture(name));

http.Response jsonResponse(String body, [int status = 200]) =>
    http.Response.bytes(utf8.encode(body), status, headers: {'content-type': 'application/json'});

Future<void> setUpLocale() async {
  Intl.defaultLocale = 'fr';
  await initializeDateFormatting('fr');
}

/// Faux serveur : « MÉTHODE /chemin/ » → réponse.
class FakeBackend {
  FakeBackend(this.routes);

  final Map<String, http.Response Function(http.Request request)> routes;
  final requests = <http.Request>[];

  late final MockClient client = MockClient((request) async {
    requests.add(request);
    final path = request.url.path.replaceFirst('/api/v1', '');
    final handler = routes['${request.method} $path'];
    if (handler == null) return jsonResponse('{"detail": "Route de test absente : ${request.method} $path"}', 404);
    return handler(request);
  });

  ApiClient api({String? access, String? refresh}) => ApiClient(
        baseUrl: 'http://test/api/v1',
        tokens: MemoryTokenStorage(access: access, refresh: refresh),
        httpClient: client,
      );

  Iterable<String> get calls => requests.map((r) => '${r.method} ${r.url.path.replaceFirst('/api/v1', '')}');
}

/// Routes standard rejouant les fixtures.
Map<String, http.Response Function(http.Request)> catalogRoutes() => {
      'GET /catalog/categories/': (_) => jsonResponse(fixture('categories')),
      'GET /catalog/products/': (_) => jsonResponse(fixture('products')),
      'GET /catalog/products/robe-audace/': (_) => jsonResponse(fixture('product_detail')),
      'GET /promotions/': (_) => jsonResponse(fixture('promotions')),
    };
