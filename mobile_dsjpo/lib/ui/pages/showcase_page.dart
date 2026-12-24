import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/api_exception.dart';
import '../../cubits/auth/auth_cubit.dart';
import '../../cubits/cart/cart_cubit.dart';
import '../../cubits/catalog/product_detail_cubit.dart';
import '../../cubits/preferences/preferences_cubit.dart';
import '../../cubits/showcase/showcase_cubit.dart';
import '../../cubits/status.dart';
import '../../data/models/catalog.dart';
import '../../data/models/showcase.dart';
import '../../data/repositories/catalog_repository.dart';
import '../../utils/theme.dart';
import '../widgets/price_view.dart';
import '../widgets/product_options.dart';
import '../widgets/product_photo.dart';
import '../widgets/states.dart';
import '../widgets/turntable.dart';

/// La vitrine 3D : les looks, le portant et les pièces en apesanteur.
/// Toucher une pièce l'amène au premier plan, où elle tourne et s'achète.
class ShowcasePage extends StatelessWidget {
  const ShowcasePage({super.key});

  @override
  Widget build(BuildContext context) {
    return BlocProvider(
      create: (context) => ShowcaseCubit(context.read<CatalogRepository>())..load(),
      child: BlocListener<PreferencesCubit, PreferencesState>(
        listenWhen: (a, b) => a.currency != b.currency,
        listener: (context, _) => context.read<ShowcaseCubit>().load(),
        child: BlocBuilder<ShowcaseCubit, ShowcaseState>(
          builder: (context, state) {
            final showcase = state.showcase;
            if (state.status == Status.failure && showcase.isEmpty) {
              return Scaffold(appBar: AppBar(title: const Text('La vitrine')), body: ErrorView(message: state.error ?? '', onRetry: () => context.read<ShowcaseCubit>().load()));
            }
            if (state.status != Status.ready && showcase.isEmpty) {
              return Scaffold(appBar: AppBar(title: const Text('La vitrine')), body: const LoadingView());
            }
            if (showcase.isEmpty) {
              return Scaffold(
                appBar: AppBar(title: const Text('La vitrine')),
                body: const MessageView(icon: Icons.view_in_ar_outlined, title: 'La vitrine se prépare', message: 'Les pièces arrivent bientôt.'),
              );
            }
            final scenes = <(String, Widget)>[
              if (showcase.looks.isNotEmpty) ('Looks', _LooksScene(looks: showcase.looks)),
              if (showcase.rack.isNotEmpty) ('Portant', _RackScene(pieces: piecesOf(showcase.rack))),
              if (showcase.floating.isNotEmpty) ('Apesanteur', _FloatingScene(pieces: piecesOf(showcase.floating))),
            ];
            return DefaultTabController(
              length: scenes.length,
              child: Scaffold(
                backgroundColor: _stageColor(context),
                appBar: AppBar(
                  backgroundColor: _stageColor(context),
                  title: const Text('La vitrine'),
                  bottom: TabBar(
                    tabs: [for (final s in scenes) Tab(text: s.$1)],
                    dividerColor: Colors.transparent,
                    indicatorSize: TabBarIndicatorSize.label,
                    labelStyle: const TextStyle(fontFamily: AppTheme.fontFamily, fontWeight: FontWeight.w700),
                  ),
                ),
                // Les scènes ont leurs propres gestes horizontaux : pas de balayage entre onglets.
                body: TabBarView(physics: const NeverScrollableScrollPhysics(), children: [for (final s in scenes) s.$2]),
              ),
            );
          },
        ),
      ),
    );
  }
}

Color _stageColor(BuildContext context) =>
    Theme.of(context).brightness == Brightness.dark ? AppColors.darkSurface : const Color(0xFFF3F5FA);

String _heroTag(ShowcasePiece piece) => 'showcase-${piece.product.id}-${piece.view.front}-${piece.view.tint}';

void _openPiece(BuildContext context, ShowcasePiece piece) {
  Navigator.of(context).push(PageRouteBuilder<void>(
    transitionDuration: const Duration(milliseconds: 550),
    reverseTransitionDuration: const Duration(milliseconds: 400),
    pageBuilder: (_, _, _) => ShowcasePiecePage(piece: piece),
    transitionsBuilder: (_, animation, _, child) => FadeTransition(opacity: CurvedAnimation(parent: animation, curve: Curves.easeOut), child: child),
  ));
}

// --- Scène 1 : les looks -------------------------------------------------------------

class _LooksScene extends StatefulWidget {
  const _LooksScene({required this.looks});

  final List<Look> looks;

  @override
  State<_LooksScene> createState() => _LooksSceneState();
}

class _LooksSceneState extends State<_LooksScene> {
  final _controller = PageController(viewportFraction: 0.62);
  int _index = 0;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final look = widget.looks[_index];
    return Column(
      children: [
        Expanded(
          child: PageView.builder(
            controller: _controller,
            itemCount: widget.looks.length,
            onPageChanged: (i) => setState(() => _index = i),
            itemBuilder: (context, i) => AnimatedBuilder(
              animation: _controller,
              builder: (context, child) {
                // Les silhouettes voisines reculent et s'estompent.
                final page = _controller.hasClients && _controller.position.haveDimensions ? _controller.page ?? 0 : 0.0;
                final distance = (page - i).abs().clamp(0.0, 1.0);
                return Opacity(
                  opacity: 1 - distance * 0.75,
                  child: Transform.scale(scale: 1 - distance * 0.18, alignment: Alignment.bottomCenter, child: child),
                );
              },
              child: GestureDetector(
                onTap: () => i == _index ? _showPieces(context, widget.looks[i]) : _controller.animateToPage(i, duration: const Duration(milliseconds: 450), curve: Curves.easeOutCubic),
                child: Padding(padding: const EdgeInsets.only(top: 16), child: CutoutImage(url: widget.looks[i].image, label: widget.looks[i].name)),
              ),
            ),
          ),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(24, 12, 24, 24),
          child: Column(
            children: [
              Text(look.name, style: theme.textTheme.titleLarge, textAlign: TextAlign.center),
              const SizedBox(height: 4),
              Text('${look.products.length} pièce${look.products.length > 1 ? 's' : ''}', style: theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
              const SizedBox(height: 14),
              FilledButton(
                onPressed: look.products.isEmpty ? null : () => _showPieces(context, look),
                child: const Text('Voir les pièces du look'),
              ),
            ],
          ),
        ),
      ],
    );
  }

  void _showPieces(BuildContext context, Look look) {
    if (look.products.isEmpty) return;
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (sheet) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
          children: [
            Padding(padding: const EdgeInsets.fromLTRB(8, 0, 8, 12), child: Text(look.name, style: Theme.of(sheet).textTheme.titleLarge)),
            for (final p in look.products)
              ListTile(
                contentPadding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                leading: SizedBox(width: 56, height: 56, child: p.views.isNotEmpty ? CutoutImage.view(p.views.first, label: p.name) : ProductPhoto(url: p.image, label: p.name, radius: 12)),
                title: Text(p.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                subtitle: PriceView(price: p.price, original: p.originalPrice),
                trailing: const Icon(Icons.chevron_right),
                onTap: () {
                  Navigator.of(sheet).pop();
                  if (p.views.isNotEmpty) {
                    _openPiece(context, (product: p, view: p.views.first));
                  } else {
                    context.push('/product/${p.slug}');
                  }
                },
              ),
          ],
        ),
      ),
    );
  }
}

// --- Scène 2 : le portant ------------------------------------------------------------

class _RackScene extends StatefulWidget {
  const _RackScene({required this.pieces});

  final List<ShowcasePiece> pieces;

  @override
  State<_RackScene> createState() => _RackSceneState();
}

class _RackSceneState extends State<_RackScene> with SingleTickerProviderStateMixin {
  late final AnimationController _sway = AnimationController(vsync: this, duration: const Duration(seconds: 6));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.of(context).disableAnimations) {
      _sway.stop();
    } else if (!_sway.isAnimating) {
      _sway.repeat();
    }
  }

  @override
  void dispose() {
    _sway.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return LayoutBuilder(
      builder: (context, constraints) {
        final width = (constraints.maxWidth * 0.42).clamp(130.0, 220.0);
        return Stack(
          children: [
            // La tringle.
            Positioned(
              left: 0,
              right: 0,
              top: 36,
              child: Container(
                height: 5,
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(3),
                  gradient: const LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [Color(0xFFC9D0DC), Color(0xFF8F98A8)]),
                  boxShadow: [BoxShadow(color: AppColors.navy.withValues(alpha: 0.15), blurRadius: 8, offset: const Offset(0, 3))],
                ),
              ),
            ),
            ListView.separated(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.fromLTRB(20, 24, 20, 0),
              itemCount: widget.pieces.length,
              separatorBuilder: (_, _) => const SizedBox(width: 6),
              itemBuilder: (context, i) {
                final piece = widget.pieces[i];
                return AnimatedBuilder(
                  animation: _sway,
                  builder: (_, child) => Transform.rotate(
                    angle: math.sin((_sway.value + i * 0.13) * 2 * math.pi) * 0.02,
                    alignment: Alignment.topCenter,
                    child: child,
                  ),
                  child: Semantics(
                    button: true,
                    label: '${piece.product.name}${piece.view.color != null ? ', ${piece.view.color!.name}' : ''}, voir en 3D',
                    child: GestureDetector(
                      onTap: () => _openPiece(context, piece),
                      child: SizedBox(
                        width: width,
                        child: Column(
                          children: [
                            CustomPaint(size: const Size(56, 30), painter: _HookPainter(theme.colorScheme.onSurfaceVariant)),
                            Expanded(
                              child: Hero(
                                tag: _heroTag(piece),
                                child: CutoutImage.view(piece.view, label: piece.product.name, alignment: Alignment.topCenter),
                              ),
                            ),
                            Padding(
                              padding: const EdgeInsets.fromLTRB(4, 10, 4, 24),
                              child: Column(
                                children: [
                                  Text(piece.product.name, maxLines: 1, overflow: TextOverflow.ellipsis, style: theme.textTheme.labelLarge),
                                  const SizedBox(height: 2),
                                  PriceView(price: piece.product.price, original: piece.product.originalPrice),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                );
              },
            ),
          ],
        );
      },
    );
  }
}

/// Le cintre.
class _HookPainter extends CustomPainter {
  _HookPainter(this.color);

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.2
      ..strokeCap = StrokeCap.round;
    final w = size.width, h = size.height;
    final hook = Path()
      ..moveTo(w * 0.5, h * 0.42)
      ..cubicTo(w * 0.5, h * 0.05, w * 0.72, h * 0.0, w * 0.72, h * 0.2)
      ..cubicTo(w * 0.72, h * 0.36, w * 0.6, h * 0.42, w * 0.5, h * 0.5);
    final bar = Path()
      ..moveTo(w * 0.5, h * 0.5)
      ..lineTo(w * 0.04, h * 0.95)
      ..lineTo(w * 0.96, h * 0.95)
      ..close();
    canvas.drawPath(hook, paint);
    canvas.drawPath(bar, paint);
  }

  @override
  bool shouldRepaint(_HookPainter oldDelegate) => oldDelegate.color != color;
}

// --- Scène 3 : en apesanteur ---------------------------------------------------------

class _FloatingScene extends StatefulWidget {
  const _FloatingScene({required this.pieces});

  final List<ShowcasePiece> pieces;

  @override
  State<_FloatingScene> createState() => _FloatingSceneState();
}

class _FloatingSceneState extends State<_FloatingScene> with SingleTickerProviderStateMixin {
  late final AnimationController _float = AnimationController(vsync: this, duration: const Duration(seconds: 7));

  /// Décalage du doigt : les pièces proches bougent plus que les lointaines (parallaxe).
  Offset _pan = Offset.zero;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.of(context).disableAnimations) {
      _float.stop();
    } else if (!_float.isAnimating) {
      _float.repeat();
    }
  }

  @override
  void dispose() {
    _float.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    const golden = 0.6180339887;
    return LayoutBuilder(
      builder: (context, constraints) {
        final size = constraints.biggest;
        final base = (size.shortestSide * 0.42).clamp(110.0, 260.0);
        // Position et profondeur déterministes : la scène est la même à chaque visite.
        final items = [
          for (var i = 0; i < widget.pieces.length; i++)
            (
              piece: widget.pieces[i],
              x: 0.16 + ((i * golden + 0.12) % 1) * 0.68,
              y: 0.14 + ((i * 0.4142 + 0.31) % 1) * 0.70,
              depth: (i * 0.7548 + 0.5) % 1, // 0 = loin, 1 = près
              phase: i * 0.37,
            ),
        ]..sort((a, b) => a.depth.compareTo(b.depth)); // les plus proches par-dessus
        return GestureDetector(
          onPanUpdate: (d) => setState(() => _pan = Offset((_pan.dx + d.delta.dx).clamp(-60, 60), (_pan.dy + d.delta.dy).clamp(-40, 40))),
          onPanEnd: (_) => setState(() => _pan = Offset.zero),
          child: Container(
            color: Colors.transparent,
            child: AnimatedBuilder(
              animation: _float,
              builder: (context, _) => Stack(
                clipBehavior: Clip.none,
                children: [
                  for (final item in items)
                    _floater(context, item.piece, size, base, item.x, item.y, item.depth, item.phase),
                ],
              ),
            ),
          ),
        );
      },
    );
  }

  Widget _floater(BuildContext context, ShowcasePiece piece, Size size, double base, double x, double y, double depth, double phase) {
    final t = (_float.value + phase) * 2 * math.pi;
    final scale = 0.55 + depth * 0.6;
    final w = base * scale;
    final bob = math.sin(t) * 10 * scale;
    final parallax = _pan * (0.3 + depth);
    final transform = Matrix4.identity()
      ..setEntry(3, 2, 0.0012)
      ..rotateY(math.sin(t) * 0.25)
      ..rotateZ(math.sin(t + 1) * 0.08);
    return AnimatedPositioned(
      duration: const Duration(milliseconds: 300),
      curve: Curves.easeOut,
      left: x * size.width - w / 2 + parallax.dx,
      top: y * size.height - w / 2 + bob + parallax.dy,
      width: w,
      height: w,
      child: Opacity(
        opacity: 0.55 + depth * 0.45,
        child: Semantics(
          button: true,
          label: '${piece.product.name}${piece.view.color != null ? ', ${piece.view.color!.name}' : ''}, voir en 3D',
          child: GestureDetector(
            onTap: () => _openPiece(context, piece),
            child: Transform(
              alignment: Alignment.center,
              transform: transform,
              child: Hero(tag: _heroTag(piece), child: CutoutImage.view(piece.view, label: piece.product.name)),
            ),
          ),
        ),
      ),
    );
  }
}

// --- La pièce au premier plan --------------------------------------------------------

class ShowcasePiecePage extends StatelessWidget {
  const ShowcasePiecePage({super.key, required this.piece});

  final ShowcasePiece piece;

  @override
  Widget build(BuildContext context) {
    return BlocProvider(
      create: (context) => ProductDetailCubit(context.read<CatalogRepository>())..load(piece.product.slug),
      child: _PieceBody(piece: piece),
    );
  }
}

class _PieceBody extends StatefulWidget {
  const _PieceBody({required this.piece});

  final ShowcasePiece piece;

  @override
  State<_PieceBody> createState() => _PieceBodyState();
}

class _PieceBodyState extends State<_PieceBody> {
  late ShowcaseView _view = widget.piece.view;
  bool _adding = false;
  bool _added = false;
  bool _colorApplied = false;

  ShowcaseProduct get _product => widget.piece.product;

  /// Le coloris montré devient le coloris choisi (et inversement).
  void _onState(BuildContext context, ProductDetailState state) {
    final product = state.product;
    if (product == null) return;
    if (!_colorApplied) {
      _colorApplied = true;
      final wanted = _view.color;
      if (wanted != null && state.color != wanted && product.colors.contains(wanted)) {
        context.read<ProductDetailCubit>().selectColor(wanted);
        return;
      }
    }
    final color = state.color;
    if (color != null && color != _view.color && _product.views.any((v) => v.color == color)) {
      setState(() => _view = _product.viewFor(color));
    }
  }

  void _showView(ShowcaseView view) {
    setState(() => _view = view);
    final color = view.color;
    final cubit = context.read<ProductDetailCubit>();
    if (color != null && cubit.state.color != color && (cubit.state.product?.colors.contains(color) ?? false)) {
      cubit.selectColor(color);
    }
  }

  Future<void> _add(Variant variant) async {
    if (!context.read<AuthCubit>().state.isAuthenticated) {
      context.push('/login');
      return;
    }
    setState(() => _adding = true);
    try {
      await context.read<CartCubit>().add(variant.id);
      if (mounted) setState(() => _added = true);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, error.message);
    } finally {
      if (mounted) setState(() => _adding = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      backgroundColor: _stageColor(context),
      appBar: AppBar(backgroundColor: _stageColor(context), title: Text(_product.name)),
      body: BlocConsumer<ProductDetailCubit, ProductDetailState>(
        listener: _onState,
        listenWhen: (a, b) => a.product != b.product || a.color != b.color || a.size != b.size,
        builder: (context, state) {
          return Column(
            children: [
              Expanded(
                child: Hero(
                  tag: _heroTag(widget.piece),
                  flightShuttleBuilder: (_, _, _, _, _) => CutoutImage.view(widget.piece.view),
                  child: Turntable(view: _view, label: _product.name),
                ),
              ),
              Text(_view.canTurnAround ? 'Glissez pour faire tourner' : 'Glissez pour voir de trois quarts',
                  style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
              if (_product.views.length > 1)
                SizedBox(
                  height: 74,
                  child: ListView.separated(
                    scrollDirection: Axis.horizontal,
                    padding: const EdgeInsets.fromLTRB(20, 10, 20, 4),
                    itemCount: _product.views.length,
                    separatorBuilder: (_, _) => const SizedBox(width: 8),
                    itemBuilder: (context, i) {
                      final view = _product.views[i];
                      final selected = view == _view;
                      return Semantics(
                        button: true,
                        selected: selected,
                        label: view.color?.name ?? _product.name,
                        child: GestureDetector(
                          onTap: () => _showView(view),
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 180),
                            width: 60,
                            padding: const EdgeInsets.all(6),
                            decoration: BoxDecoration(
                              color: theme.colorScheme.surface,
                              borderRadius: BorderRadius.circular(14),
                              border: Border.all(color: selected ? theme.colorScheme.primary : theme.colorScheme.outlineVariant, width: selected ? 2 : 1),
                            ),
                            child: CutoutImage.view(view),
                          ),
                        ),
                      );
                    },
                  ),
                ),
              _QuickBuyPanel(
                state: state,
                fallback: _product,
                adding: _adding,
                added: _added,
                onAdd: _add,
                onChanged: () => setState(() => _added = false),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _QuickBuyPanel extends StatelessWidget {
  const _QuickBuyPanel({required this.state, required this.fallback, required this.adding, required this.added, required this.onAdd, required this.onChanged});

  final ProductDetailState state;
  final ShowcaseProduct fallback;
  final bool adding;
  final bool added;
  final Future<void> Function(Variant) onAdd;
  final VoidCallback onChanged;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final product = state.product;
    final cubit = context.read<ProductDetailCubit>();
    final variant = state.variant;
    final canAdd = variant != null && variant.inStock && !adding;
    String? hint;
    if (product != null) {
      if (product.needsColor && state.color == null) {
        hint = 'Choisissez une couleur.';
      } else if (product.needsSize && state.size == null) {
        hint = 'Choisissez une taille.';
      } else if (variant == null || !variant.inStock) {
        hint = 'Cette combinaison est épuisée.';
      }
    }
    return Container(
      width: double.infinity,
      decoration: BoxDecoration(
        color: theme.colorScheme.surface,
        borderRadius: const BorderRadius.vertical(top: Radius.circular(28)),
        boxShadow: [BoxShadow(color: AppColors.navy.withValues(alpha: 0.08), blurRadius: 24, offset: const Offset(0, -6))],
      ),
      padding: const EdgeInsets.fromLTRB(24, 20, 24, 16),
      child: SafeArea(
        top: false,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              children: [
                Expanded(child: Text(fallback.name, style: theme.textTheme.titleLarge, maxLines: 2, overflow: TextOverflow.ellipsis)),
                const SizedBox(width: 12),
                PriceView(price: variant?.price ?? fallback.price, original: variant != null ? variant.originalPrice : fallback.originalPrice),
              ],
            ),
            if (state.status == Status.failure)
              Padding(padding: const EdgeInsets.only(top: 12), child: Text(state.error ?? '', style: TextStyle(color: theme.colorScheme.error)))
            else if (product == null)
              const Padding(padding: EdgeInsets.symmetric(vertical: 20), child: Center(child: CircularProgressIndicator()))
            else ...[
              if (product.needsColor && product.colors.length > 1) ...[
                const SizedBox(height: 16),
                OptionTitle(title: 'Couleur', value: state.color?.name),
                const SizedBox(height: 10),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      for (final c in product.colors)
                        Padding(
                          padding: const EdgeInsets.only(right: 10),
                          child: ColorDot(color: c, selected: state.color == c, available: state.isColorAvailable(c), onTap: () {
                            if (state.color != c) cubit.selectColor(c);
                            onChanged();
                          }),
                        ),
                    ],
                  ),
                ),
              ],
              if (product.needsSize) ...[
                const SizedBox(height: 16),
                OptionTitle(title: 'Taille', value: state.size?.name),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final s in product.sizes)
                      SizeBox(label: s.name, selected: state.size == s, available: state.isSizeAvailable(s), onTap: () {
                        cubit.selectSize(s);
                        onChanged();
                      }),
                  ],
                ),
              ],
              if (hint != null) ...[
                const SizedBox(height: 10),
                Text(hint, style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant, fontWeight: FontWeight.w600)),
              ],
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    // Bleu pour ajouter, orange une fois ajouté : l'œil voit tout de suite que c'est fait.
                    child: FilledButton(
                      style: added ? null : FilledButton.styleFrom(backgroundColor: theme.colorScheme.primary, foregroundColor: theme.colorScheme.onPrimary),
                      onPressed: canAdd ? () => onAdd(variant) : null,
                      child: adding
                          ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2.4))
                          : Text(added ? 'Ajouté au panier ✓' : 'Ajouter au panier'),
                    ),
                  ),
                  const SizedBox(width: 10),
                  IconButton.outlined(
                    tooltip: added ? 'Voir le panier' : 'Fiche complète',
                    onPressed: () => added ? context.go('/cart') : context.push('/product/${fallback.slug}'),
                    icon: Icon(added ? Icons.shopping_bag_outlined : Icons.info_outline),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}
