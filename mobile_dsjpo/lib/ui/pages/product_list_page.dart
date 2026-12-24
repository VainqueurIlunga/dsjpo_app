import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../cubits/catalog/product_list_cubit.dart';
import '../../cubits/preferences/preferences_cubit.dart';
import '../../cubits/status.dart';
import '../../data/repositories/catalog_repository.dart';
import '../widgets/product_card.dart';
import '../widgets/states.dart';

/// Produits d'une catégorie, résultats de recherche ou toutes les nouveautés.
class ProductListPage extends StatelessWidget {
  const ProductListPage({super.key, this.category, this.search = false});

  final String? category;
  final bool search;

  @override
  Widget build(BuildContext context) {
    return BlocProvider(
      create: (context) {
        final cubit = ProductListCubit(context.read<CatalogRepository>(), ProductQuery(category: category));
        if (!search) cubit.load();
        return cubit;
      },
      child: _ProductListView(search: search),
    );
  }
}

class _ProductListView extends StatefulWidget {
  const _ProductListView({required this.search});

  final bool search;

  @override
  State<_ProductListView> createState() => _ProductListViewState();
}

class _ProductListViewState extends State<_ProductListView> {
  final _scroll = ScrollController();

  @override
  void initState() {
    super.initState();
    _scroll.addListener(() {
      if (_scroll.position.extentAfter < 600) context.read<ProductListCubit>().loadMore();
    });
  }

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final cubit = context.read<ProductListCubit>();
    return BlocListener<PreferencesCubit, PreferencesState>(
      listenWhen: (a, b) => a.currency != b.currency,
      listener: (_, _) => cubit.load(),
      child: BlocBuilder<ProductListCubit, ProductListState>(
        builder: (context, state) => Scaffold(
          appBar: AppBar(
            title: widget.search
                ? TextField(
                    autofocus: true,
                    textInputAction: TextInputAction.search,
                    decoration: const InputDecoration(hintText: 'Rechercher une pièce…', border: InputBorder.none, enabledBorder: InputBorder.none, focusedBorder: InputBorder.none),
                    onSubmitted: (text) => cubit.load(state.query.copyWith(search: text)),
                  )
                : Text(state.category?.name ?? 'Nouveautés'),
            actions: [
              PopupMenuButton<ProductSort>(
                tooltip: 'Trier',
                icon: const Icon(Icons.swap_vert),
                initialValue: state.query.sort,
                onSelected: (sort) => cubit.load(state.query.copyWith(sort: sort)),
                itemBuilder: (_) => [for (final s in ProductSort.values) PopupMenuItem(value: s, child: Text(s.label))],
              ),
            ],
          ),
          body: switch (state.status) {
            Status.initial => const MessageView(icon: Icons.search, title: 'Que cherchez-vous ?', message: 'Robe, chemise, sac…'),
            Status.loading => const LoadingView(),
            Status.failure => ErrorView(message: state.error ?? '', onRetry: cubit.load),
            Status.ready => CustomScrollView(
                controller: _scroll,
                slivers: [
                  if (state.category != null && state.category!.children.isNotEmpty)
                    SliverToBoxAdapter(
                      child: SizedBox(
                        height: 60,
                        child: ListView(
                          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 10),
                          scrollDirection: Axis.horizontal,
                          children: [
                            for (final child in state.category!.children)
                              Padding(
                                padding: const EdgeInsets.only(right: 8),
                                child: ActionChip(label: Text(child.name), onPressed: () => context.push('/products?category=${child.slug}')),
                              ),
                          ],
                        ),
                      ),
                    ),
                  SliverPadding(
                    padding: const EdgeInsets.fromLTRB(20, 8, 20, 12),
                    sliver: SliverToBoxAdapter(
                      child: Row(
                        children: [
                          Text('${state.count} pièce${state.count > 1 ? 's' : ''}', style: Theme.of(context).textTheme.bodyMedium),
                          const Spacer(),
                          FilterChip(
                            label: const Text('Disponibles'),
                            selected: state.query.inStock,
                            onSelected: (v) => cubit.load(state.query.copyWith(inStock: v)),
                          ),
                        ],
                      ),
                    ),
                  ),
                  if (state.products.isEmpty)
                    const SliverFillRemaining(
                      hasScrollBody: false,
                      child: MessageView(icon: Icons.search_off, title: 'Aucune pièce trouvée', message: 'Essayez une autre recherche ou retirez un filtre.'),
                    )
                  else
                    SliverPadding(padding: const EdgeInsets.symmetric(horizontal: 20), sliver: ProductGrid(products: state.products)),
                  SliverToBoxAdapter(child: state.loadingMore ? const LoadingView() : const SizedBox(height: 32)),
                ],
              ),
          },
        ),
      ),
    );
  }
}
