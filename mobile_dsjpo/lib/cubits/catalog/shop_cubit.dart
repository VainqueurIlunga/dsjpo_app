import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../core/api/api_exception.dart';
import '../../data/models/catalog.dart';
import '../../data/repositories/catalog_repository.dart';
import '../status.dart';

class ShopState extends Equatable {
  const ShopState({this.status = Status.initial, this.categories = const [], this.featured = const [], this.newest = const [], this.promotions = const [], this.error});

  final Status status;
  final List<Category> categories;
  final List<ProductSummary> featured;
  final List<ProductSummary> newest;
  final List<Promotion> promotions;
  final String? error;

  @override
  List<Object?> get props => [status, categories, featured, newest, promotions, error];
}

/// Page d'accueil de la boutique : univers, sélection, nouveautés, promotion en cours.
class ShopCubit extends Cubit<ShopState> {
  ShopCubit(this._repository) : super(const ShopState());

  final CatalogRepository _repository;

  Future<void> load() async {
    if (state.status != Status.ready) emit(const ShopState(status: Status.loading));
    try {
      final results = await Future.wait([
        _repository.categories(),
        _repository.products(const ProductQuery(featured: true)),
        _repository.products(const ProductQuery()),
        _repository.promotions(),
      ]);
      emit(ShopState(
        status: Status.ready,
        categories: results[0] as List<Category>,
        featured: (results[1] as Paginated<ProductSummary>).results,
        newest: (results[2] as Paginated<ProductSummary>).results,
        promotions: results[3] as List<Promotion>,
      ));
    } on ApiException catch (error) {
      emit(ShopState(status: Status.failure, error: error.message));
    }
  }
}
