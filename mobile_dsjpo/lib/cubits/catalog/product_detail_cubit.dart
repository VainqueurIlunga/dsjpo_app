import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../core/api/api_exception.dart';
import '../../data/models/catalog.dart';
import '../../data/repositories/catalog_repository.dart';
import '../status.dart';

class ProductDetailState extends Equatable {
  const ProductDetailState({this.status = Status.initial, this.product, this.size, this.color, this.error});

  final Status status;
  final ProductDetail? product;
  final SizeOption? size;
  final ColorOption? color;
  final String? error;

  /// Variante choisie, ou null tant que le choix est incomplet.
  Variant? get variant {
    final p = product;
    if (p == null) return null;
    if ((p.needsSize && size == null) || (p.needsColor && color == null)) return null;
    return p.variantFor(size: size, color: color);
  }

  /// Une taille est-elle disponible dans la couleur choisie ?
  bool isSizeAvailable(SizeOption s) =>
      product?.variants.any((v) => v.size == s && (color == null || v.color == color) && v.inStock) ?? false;

  bool isColorAvailable(ColorOption c) =>
      product?.variants.any((v) => v.color == c && (size == null || v.size == size) && v.inStock) ?? false;

  /// Photos de la couleur choisie (ou toutes s'il n'y en a pas).
  List<ProductImage> get images {
    final all = product?.images ?? const <ProductImage>[];
    if (color == null) return all;
    final forColor = all.where((i) => i.colorId == color!.id).toList();
    return forColor.isEmpty ? all : forColor;
  }

  ProductDetailState copyWith({Status? status, ProductDetail? product, SizeOption? Function()? size, ColorOption? Function()? color, String? Function()? error}) => ProductDetailState(
        status: status ?? this.status,
        product: product ?? this.product,
        size: size != null ? size() : this.size,
        color: color != null ? color() : this.color,
        error: error != null ? error() : this.error,
      );

  @override
  List<Object?> get props => [status, product, size, color, error];
}

class ProductDetailCubit extends Cubit<ProductDetailState> {
  ProductDetailCubit(this._repository) : super(const ProductDetailState());

  final CatalogRepository _repository;

  Future<void> load(String slug) async {
    emit(state.copyWith(status: state.product == null ? Status.loading : state.status, error: () => null));
    try {
      final product = await _repository.product(slug);
      // Présélectionne ce qui n'offre qu'un seul choix.
      emit(state.copyWith(
        status: Status.ready,
        product: product,
        size: () => state.size ?? (product.sizes.length == 1 ? product.sizes.first : null),
        color: () => state.color ?? (product.colors.length == 1 ? product.colors.first : null),
      ));
    } on ApiException catch (error) {
      emit(state.copyWith(status: Status.failure, error: () => error.message));
    }
  }

  void selectSize(SizeOption size) => emit(state.copyWith(size: () => state.size == size ? null : size));

  void selectColor(ColorOption color) => emit(state.copyWith(color: () => state.color == color ? null : color));
}
