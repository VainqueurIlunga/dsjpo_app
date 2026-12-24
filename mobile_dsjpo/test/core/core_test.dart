import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:mobile_dsjpo/core/api/api_exception.dart';
import 'package:mobile_dsjpo/core/money.dart';
import 'package:mobile_dsjpo/core/storage/token_storage.dart';

import '../helpers.dart';

String normalize(String s) => s.replaceAll(RegExp(r'\s'), ' ');

void main() {
  group('ApiException', () {
    test('lit les erreurs de champ renvoyées par l’inscription', () {
      final error = ApiException.fromResponse(400, fixture('register_error'));
      expect(error.fieldError('email'), 'Un compte existe déjà avec cette adresse e-mail.');
      expect(error.fieldError('first_name'), isNotNull);
      expect(error.message, contains('Un compte existe déjà'));
    });

    test('lit « detail » et donne un message par défaut aux erreurs serveur', () {
      expect(ApiException.fromResponse(404, '{"detail": "Pas trouvé."}').message, 'Pas trouvé.');
      expect(ApiException.fromResponse(500, '<html>').message, contains('problème'));
      expect(ApiException.fromResponse(429, '').message, contains('Trop de tentatives'));
    });

    test('aplatit les erreurs imbriquées (liste de problèmes du panier)', () {
      final error = ApiException.fromResponse(400, '{"cart": ["A n’est plus disponible.", "B : 1 disponible(s)."]}');
      expect(error.message, 'A n’est plus disponible.\nB : 1 disponible(s).');
    });
  });

  group('Money', () {
    test('format CDF sans décimales et USD avec centimes', () {
      expect(normalize(const Money(1256000, 'CDF').format()), '1 256 000 CDF');
      expect(normalize(const Money(20.5, 'USD').format()), '20,50 USD');
    });

    test('parseNum accepte texte et nombre', () {
      expect(parseNum('2800.0000'), 2800);
      expect(parseNum(2800.0), 2800);
      expect(parseNum(null), isNull);
    });
  });

  group('ApiClient', () {
    test('joint le jeton et la monnaie choisie', () async {
      final backend = FakeBackend({'GET /cart/': (_) => jsonResponse(fixture('cart'))});
      final api = backend.api(access: 'A1', refresh: 'R1')..currency = () => 'USD';
      await api.get('cart/');
      final request = backend.requests.single;
      expect(request.headers['Authorization'], 'Bearer A1');
      expect(request.url.queryParameters['currency'], 'USD');
    });

    test('renouvelle la session une seule fois puis rejoue les requêtes', () async {
      var refreshes = 0;
      final backend = FakeBackend({
        'GET /cart/': (r) => r.headers['Authorization'] == 'Bearer A2' ? jsonResponse(fixture('cart')) : jsonResponse('{"detail":"expiré"}', 401),
        'POST /auth/token/refresh/': (_) {
          refreshes++;
          return jsonResponse('{"access": "A2", "refresh": "R2"}');
        },
      });
      final api = backend.api(access: 'A1', refresh: 'R1');
      await Future.wait([api.get('cart/'), api.get('cart/'), api.get('cart/')]);
      expect(refreshes, 1);
      expect(await api.tokens.readRefresh(), 'R2');
    });

    test('session impossible à renouveler : jetons effacés et alerte', () async {
      var expired = false;
      final backend = FakeBackend({
        'GET /cart/': (_) => jsonResponse('{"detail":"expiré"}', 401),
        'POST /auth/token/refresh/': (_) => jsonResponse('{"detail":"révoqué"}', 401),
      });
      final api = backend.api(access: 'A1', refresh: 'R1')..onSessionExpired = () => expired = true;
      await expectLater(api.get('cart/'), throwsA(isA<ApiException>().having((e) => e.statusCode, 'statusCode', 401)));
      expect(expired, isTrue);
      expect(await (api.tokens as MemoryTokenStorage).readAccess(), isNull);
    });

    test('pas de réseau : message clair', () async {
      final backend = FakeBackend({'GET /cart/': (_) => throw http.ClientException('hors ligne')});
      await expectLater(backend.api().get('cart/'), throwsA(isA<ApiException>().having((e) => e.message, 'message', contains('connexion'))));
    });
  });
}
