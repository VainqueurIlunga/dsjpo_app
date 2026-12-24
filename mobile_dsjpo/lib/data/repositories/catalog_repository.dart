import '../../core/api/api_client.dart';
import '../models/catalog.dart';
import '../models/showcase.dart';

enum ProductSort {
  newest('newest', 'Nouveautés'),
  priceAsc('price', 'Prix croissant'),
  priceDesc('-price', 'Prix décroissant'),
  name('name', 'Nom');

  const ProductSort(this.value, this.label);
  final String value;
  final String label;
}

class ProductQuery {
  const ProductQuery({this.category, this.search, this.sizeId, this.colorId, this.inStock = false, this.featured = false, this.sort = ProductSort.newest});

  final String? category;
  final String? search;
  final int? sizeId;
  final int? colorId;
  final bool inStock;
  final bool featured;
  final ProductSort sort;

  Map<String, String> toParams(int page) => {
        'page': '$page',
        'ordering': sort.value,
        'category': ?category,
        if (search?.trim().isNotEmpty ?? false) 'q': search!.trim(),
        if (sizeId != null) 'size': '$sizeId',
        if (colorId != null) 'color': '$colorId',
        if (inStock) 'in_stock': 'true',
        if (featured) 'featured': 'true',
      };

  ProductQuery copyWith({String? search, ProductSort? sort, int? Function()? sizeId, int? Function()? colorId, bool? inStock}) => ProductQuery(
        category: category,
        search: search ?? this.search,
        sizeId: sizeId != null ? sizeId() : this.sizeId,
        colorId: colorId != null ? colorId() : this.colorId,
        inStock: inStock ?? this.inStock,
        featured: featured,
        sort: sort ?? this.sort,
      );
}

class CatalogRepository {
  CatalogRepository(this._api);

  final ApiClient _api;

  Future<List<Category>> categories() async =>
      (await _api.get('catalog/categories/') as List).map((e) => Category.fromJson(e as Json)).toList();

  Future<Category> category(String slug) async => Category.fromJson(await _api.get('catalog/categories/$slug/') as Json);

  Future<Paginated<ProductSummary>> products(ProductQuery query, {int page = 1}) async => Paginated.fromJson(
        await _api.get('catalog/products/', query: query.toParams(page)) as Json,
        ProductSummary.fromJson,
      );

  Future<ProductDetail> product(String slug) async =>
      ProductDetail.fromJson(await _api.get('catalog/products/$slug/') as Json);

  Future<Showcase> showcase() async => Showcase.fromJson(await _api.get('catalog/showcase/') as Json);

  Future<List<Promotion>> promotions() async =>
      (await _api.get('promotions/') as List).map((e) => Promotion.fromJson(e as Json)).toList();
}
