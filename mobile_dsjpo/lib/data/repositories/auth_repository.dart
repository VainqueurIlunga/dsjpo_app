import '../../core/api/api_client.dart';
import '../models/account.dart';
import '../models/catalog.dart';

class AuthRepository {
  AuthRepository(this._api);

  final ApiClient _api;

  Future<bool> hasSession() async => await _api.tokens.readRefresh() != null;

  Future<User> login({required String email, required String password}) async {
    final data = await _api.post('auth/token/', body: {'email': email.trim(), 'password': password}) as Json;
    await _api.tokens.save(access: data['access'] as String, refresh: data['refresh'] as String);
    return me();
  }

  Future<User> register({
    required String email,
    required String password,
    required String firstName,
    required String lastName,
    String phone = '',
  }) async {
    final data = await _api.post('auth/register/', body: {
      'email': email.trim(),
      'password': password,
      'first_name': firstName.trim(),
      'last_name': lastName.trim(),
      if (phone.trim().isNotEmpty) 'phone': phone.trim(),
    }) as Json;
    final tokens = data['tokens'] as Json;
    await _api.tokens.save(access: tokens['access'] as String, refresh: tokens['refresh'] as String);
    return User.fromJson(data['user'] as Json);
  }

  Future<User> me() async => User.fromJson(await _api.get('auth/me/') as Json);

  Future<User> updateProfile({String? firstName, String? lastName, String? phone}) async {
    final data = await _api.patch('auth/me/', body: {
      'first_name': ?firstName,
      'last_name': ?lastName,
      'phone': ?phone,
    }) as Json;
    return User.fromJson(data);
  }

  /// Envoie l'e-mail « mot de passe oublié » ; la réponse est la même que le compte existe ou non.
  Future<String> requestPasswordReset(String email) async {
    final data = await _api.post('auth/password/reset/', body: {'email': email.trim()}) as Json;
    return data['detail'] as String;
  }

  /// Suppression du compte (confirmée par le mot de passe), puis déconnexion locale.
  Future<void> deleteAccount(String password) async {
    await _api.post('auth/me/delete/', body: {'password': password});
    await _api.tokens.clear();
  }

  Future<void> logout() async {
    final refresh = await _api.tokens.readRefresh();
    try {
      if (refresh != null) await _api.post('auth/logout/', body: {'refresh': refresh});
    } catch (_) {
      // Déconnexion locale même sans réseau.
    }
    await _api.tokens.clear();
  }
}
