import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../core/api/api_exception.dart';
import '../../data/models/catalog.dart';
import '../../data/repositories/catalog_repository.dart';
import '../status.dart';

class ProductListState extends Equatable {
  const ProductListState({required this.query, this.status = Status.initial, this.products = const [], this.count = 0, this.page = 1, this.hasMore = false, this.loadingMore = false, this.category, this.error});

  final ProductQuery query;
  final Status status;
  final List<ProductSummary> products;
  final int count;
  final int page;
  final bool hasMore;
  final bool loadingMore;
  final Category? category;
  final String? error;

  ProductListState copyWith({ProductQuery? query, Status? status, List<ProductSummary>? products, int? count, int? page, bool? hasMore, bool? loadingMore, Category? category, String? Function()? error}) => ProductListState(
        query: query ?? this.query,
        status: status ?? this.status,
        products: products ?? this.products,
        count: count ?? this.count,
        page: page ?? this.page,
        hasMore: hasMore ?? this.hasMore,
        loadingMore: loadingMore ?? this.loadingMore,
        category: category ?? this.category,
        error: error != null ? error() : this.error,
      );

  @override
  List<Object?> get props => [query.toParams(0).toString(), status, products, count, page, hasMore, loadingMore, category, error];
}

/// Liste de produits filtrée (catégorie, recherche, tri), chargée page par page.
class ProductListCubit extends Cubit<ProductListState> {
  ProductListCubit(this._repository, ProductQuery query) : super(ProductListState(query: query));

  final CatalogRepository _repository;

  Future<void> load([ProductQuery? query]) async {
    final q = query ?? state.query;
    emit(state.copyWith(query: q, status: Status.loading, error: () => null));
    try {
      final category = state.category == null && q.category != null ? await _repository.category(q.category!) : null;
      final page = await _repository.products(q);
      emit(state.copyWith(status: Status.ready, products: page.results, count: page.count, page: 1, hasMore: page.hasMore, category: category));
    } on ApiException catch (error) {
      emit(state.copyWith(status: Status.failure, error: () => error.message));
    }
  }

  Future<void> loadMore() async {
    if (!state.hasMore || state.loadingMore || state.status != Status.ready) return;
    emit(state.copyWith(loadingMore: true));
    try {
      final next = await _repository.products(state.query, page: state.page + 1);
      emit(state.copyWith(products: [...state.products, ...next.results], page: state.page + 1, hasMore: next.hasMore, loadingMore: false));
    } on ApiException catch (error) {
      emit(state.copyWith(loadingMore: false, error: () => error.message));
    }
  }
}
