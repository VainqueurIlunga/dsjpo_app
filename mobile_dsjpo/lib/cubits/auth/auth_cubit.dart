import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../core/api/api_exception.dart';
import '../../data/models/account.dart';
import '../../data/repositories/auth_repository.dart';

enum AuthStatus { unknown, authenticated, unauthenticated }

class AuthState extends Equatable {
  const AuthState._(this.status, [this.user]);

  const AuthState.unknown() : this._(AuthStatus.unknown);
  const AuthState.unauthenticated() : this._(AuthStatus.unauthenticated);
  const AuthState.authenticated(User? user) : this._(AuthStatus.authenticated, user);

  final AuthStatus status;
  final User? user;

  bool get isAuthenticated => status == AuthStatus.authenticated;

  @override
  List<Object?> get props => [status, user];
}

/// Session du client. Les erreurs de connexion / inscription remontent
/// en [ApiException] pour être affichées dans les formulaires.
class AuthCubit extends Cubit<AuthState> {
  AuthCubit(this._repository) : super(const AuthState.unknown());

  final AuthRepository _repository;

  Future<void> restore() async {
    if (!await _repository.hasSession()) return emit(const AuthState.unauthenticated());
    try {
      emit(AuthState.authenticated(await _repository.me()));
    } on ApiException catch (error) {
      // Hors ligne : la session reste ouverte, le profil sera rechargé plus tard.
      emit(error.isUnauthorized ? const AuthState.unauthenticated() : const AuthState.authenticated(null));
    }
  }

  Future<void> login(String email, String password) async {
    emit(AuthState.authenticated(await _repository.login(email: email, password: password)));
  }

  Future<void> register({required String email, required String password, required String firstName, required String lastName, String phone = ''}) async {
    final user = await _repository.register(email: email, password: password, firstName: firstName, lastName: lastName, phone: phone);
    emit(AuthState.authenticated(user));
  }

  Future<void> updateProfile({String? firstName, String? lastName, String? phone}) async {
    emit(AuthState.authenticated(await _repository.updateProfile(firstName: firstName, lastName: lastName, phone: phone)));
  }

  Future<void> deleteAccount(String password) async {
    await _repository.deleteAccount(password);
    emit(const AuthState.unauthenticated());
  }

  Future<void> logout() async {
    await _repository.logout();
    emit(const AuthState.unauthenticated());
  }

  /// La session n'a pas pu être renouvelée (jeton expiré ou révoqué).
  void sessionExpired() {
    if (state.isAuthenticated) emit(const AuthState.unauthenticated());
  }
}
