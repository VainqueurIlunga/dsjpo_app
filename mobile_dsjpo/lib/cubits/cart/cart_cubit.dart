import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../core/api/api_exception.dart';
import '../../data/models/cart.dart';
import '../../data/repositories/cart_repository.dart';
import '../status.dart';

class CartState extends Equatable {
  const CartState({this.status = Status.initial, this.cart = Cart.empty, this.error, this.busyLineId});

  final Status status;
  final Cart cart;
  final String? error;

  /// Ligne en cours de mise à jour (affiche un indicateur sur cette ligne).
  final int? busyLineId;

  CartState copyWith({Status? status, Cart? cart, String? Function()? error, int? Function()? busyLineId}) => CartState(
        status: status ?? this.status,
        cart: cart ?? this.cart,
        error: error != null ? error() : this.error,
        busyLineId: busyLineId != null ? busyLineId() : this.busyLineId,
      );

  @override
  List<Object?> get props => [status, cart, error, busyLineId];
}

/// Panier côté serveur : chaque action renvoie le panier recalculé par l'API.
class CartCubit extends Cubit<CartState> {
  CartCubit(this._repository) : super(const CartState());

  final CartRepository _repository;

  Future<void> load() async {
    emit(state.copyWith(status: state.cart.isEmpty ? Status.loading : state.status, error: () => null));
    try {
      emit(state.copyWith(status: Status.ready, cart: await _repository.cart()));
    } on ApiException catch (error) {
      emit(state.copyWith(status: Status.failure, error: () => error.message));
    }
  }

  /// Ajoute au panier ; l'erreur (stock insuffisant…) remonte à l'écran produit.
  Future<void> add(int variantId, {int quantity = 1}) async {
    final cart = await _repository.add(variantId, quantity: quantity);
    emit(state.copyWith(status: Status.ready, cart: cart, error: () => null));
  }

  Future<void> setQuantity(int lineId, int quantity) => _lineAction(lineId, () => _repository.setQuantity(lineId, quantity));

  Future<void> remove(int lineId) => _lineAction(lineId, () => _repository.remove(lineId));

  Future<void> _lineAction(int lineId, Future<Cart> Function() action) async {
    emit(state.copyWith(busyLineId: () => lineId, error: () => null));
    try {
      emit(state.copyWith(cart: await action(), busyLineId: () => null, status: Status.ready));
    } on ApiException catch (error) {
      emit(state.copyWith(busyLineId: () => null, error: () => error.message));
    }
  }

  /// Après une commande ou une déconnexion.
  void reset() => emit(const CartState());
}
