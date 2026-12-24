import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../core/api/api_exception.dart';
import '../../data/models/order.dart';
import '../../data/repositories/order_repository.dart';
import '../status.dart';

class OrdersState extends Equatable {
  const OrdersState({this.status = Status.initial, this.orders = const [], this.error});

  final Status status;
  final List<OrderSummary> orders;
  final String? error;

  @override
  List<Object?> get props => [status, orders, error];
}

class OrdersCubit extends Cubit<OrdersState> {
  OrdersCubit(this._repository) : super(const OrdersState());

  final OrderRepository _repository;

  Future<void> load() async {
    emit(OrdersState(status: state.orders.isEmpty ? Status.loading : Status.ready, orders: state.orders));
    try {
      emit(OrdersState(status: Status.ready, orders: (await _repository.orders()).results));
    } on ApiException catch (error) {
      emit(OrdersState(status: Status.failure, orders: state.orders, error: error.message));
    }
  }
}

class OrderDetailState extends Equatable {
  const OrderDetailState({this.status = Status.initial, this.order, this.busy = false, this.error, this.actionError});

  final Status status;
  final OrderDetail? order;
  final bool busy;
  final String? error;
  final String? actionError;

  @override
  List<Object?> get props => [status, order, busy, error, actionError];
}

class OrderDetailCubit extends Cubit<OrderDetailState> {
  OrderDetailCubit(this._repository, {OrderDetail? initial})
      : super(OrderDetailState(status: initial == null ? Status.initial : Status.ready, order: initial));

  final OrderRepository _repository;

  Future<void> load(String reference) async {
    emit(OrderDetailState(status: state.order == null ? Status.loading : Status.ready, order: state.order));
    try {
      emit(OrderDetailState(status: Status.ready, order: await _repository.order(reference)));
    } on ApiException catch (error) {
      emit(OrderDetailState(status: state.order == null ? Status.failure : Status.ready, order: state.order, error: error.message));
    }
  }

  Future<void> cancel() => _act((ref) => _repository.cancel(ref));

  Future<void> pay(String method) => _act((ref) => _repository.pay(ref, method));

  /// Envoie la capture du paiement. Renvoie true si elle a été acceptée pour vérification.
  Future<bool> submitProof({required String operator, required String transactionReference, required List<int> bytes, required String filename, String senderPhone = ''}) async {
    await _act((ref) => _repository.submitProof(ref, operator: operator, transactionReference: transactionReference, bytes: bytes, filename: filename, senderPhone: senderPhone));
    return state.actionError == null;
  }

  Future<void> _act(Future<OrderDetail> Function(String reference) action) async {
    final order = state.order;
    if (order == null) return;
    emit(OrderDetailState(status: Status.ready, order: order, busy: true));
    try {
      emit(OrderDetailState(status: Status.ready, order: await action(order.reference)));
    } on ApiException catch (error) {
      emit(OrderDetailState(status: Status.ready, order: order, actionError: error.message));
    }
  }
}
