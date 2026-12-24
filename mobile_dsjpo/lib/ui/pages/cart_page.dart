import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../cubits/auth/auth_cubit.dart';
import '../../cubits/cart/cart_cubit.dart';
import '../../cubits/status.dart';
import '../../data/models/cart.dart';
import '../widgets/price_view.dart';
import '../widgets/product_photo.dart';
import '../widgets/quantity_stepper.dart';
import '../widgets/motion.dart';
import '../widgets/states.dart';

class CartPage extends StatelessWidget {
  const CartPage({super.key});

  @override
  Widget build(BuildContext context) {
    final authenticated = context.select((AuthCubit c) => c.state.isAuthenticated);
    return Scaffold(
      appBar: AppBar(title: const Text('Panier')),
      body: !authenticated
          ? MessageView(
              icon: Icons.shopping_bag_outlined,
              title: 'Votre panier vous attend',
              message: 'Connectez-vous pour ajouter des pièces et commander.',
              actionLabel: 'Se connecter',
              onAction: () => context.push('/login?from=/cart'),
            )
          : BlocConsumer<CartCubit, CartState>(
              listenWhen: (a, b) => b.error != null && a.error != b.error && b.status == Status.ready,
              listener: (context, state) => showMessage(context, state.error!),
              builder: (context, state) => switch (state.status) {
                Status.initial || Status.loading => const LoadingView(),
                Status.failure => ErrorView(message: state.error ?? '', onRetry: () => context.read<CartCubit>().load()),
                Status.ready when state.cart.isEmpty => MessageView(
                    icon: Icons.shopping_bag_outlined,
                    title: 'Votre panier est vide',
                    message: 'Osez : nos nouveautés n’attendent que vous.',
                    actionLabel: 'Découvrir la boutique',
                    onAction: () => context.go('/shop'),
                  ),
                Status.ready => RefreshIndicator(
                    onRefresh: () => context.read<CartCubit>().load(),
                    child: ListView.separated(
                      padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
                      itemCount: state.cart.lines.length,
                      separatorBuilder: (_, _) => const Divider(height: 32),
                      itemBuilder: (_, i) {
                        final line = state.cart.lines[i];
                        final busy = state.busyLineId == line.id;
                        // La ligne en cours de mise à jour s'estompe ; les lignes arrivent en cascade.
                        return FadeSlideIn(
                          key: ValueKey(line.id),
                          delay: Duration(milliseconds: i < 6 ? i * 50 : 0),
                          child: AnimatedOpacity(opacity: busy ? 0.55 : 1, duration: Motion.fast, child: _CartLineTile(line: line, busy: busy)),
                        );
                      },
                    ),
                  ),
              },
            ),
      bottomNavigationBar: !authenticated
          ? null
          : BlocBuilder<CartCubit, CartState>(
              builder: (context, state) => state.cart.isEmpty ? const SizedBox.shrink() : _CheckoutBar(cart: state.cart),
            ),
    );
  }
}

class _CartLineTile extends StatelessWidget {
  const _CartLineTile({required this.line, required this.busy});

  final CartLine line;
  final bool busy;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cubit = context.read<CartCubit>();
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        GestureDetector(
          onTap: () => context.push('/product/${line.productSlug}'),
          child: SizedBox(width: 88, height: 110, child: ProductPhoto(url: line.image, label: line.productName, radius: 14)),
        ),
        const SizedBox(width: 16),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(child: Text(line.productName, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w600))),
                  IconButton(
                    visualDensity: VisualDensity.compact,
                    tooltip: 'Retirer',
                    onPressed: busy ? null : () => cubit.remove(line.id),
                    icon: const Icon(Icons.close, size: 20),
                  ),
                ],
              ),
              if (line.variantLabel.isNotEmpty)
                Text(line.variantLabel, style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
              const SizedBox(height: 6),
              PriceView(price: line.unitPrice, original: line.originalUnitPrice),
              if (line.issue != null) ...[
                const SizedBox(height: 6),
                Text(line.issue!, style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.error, fontWeight: FontWeight.w600)),
              ],
              const SizedBox(height: 10),
              Row(
                children: [
                  QuantityStepper(quantity: line.quantity, enabled: !busy, onChanged: (q) => cubit.setQuantity(line.id, q)),
                  const Spacer(),
                  if (busy)
                    const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                  else
                    SoftSwitch(child: Text(line.lineTotal.format(), key: ValueKey(line.lineTotal.format()), style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700))),
                ],
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _CheckoutBar extends StatelessWidget {
  const _CheckoutBar({required this.cart});

  final Cart cart;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return SafeArea(
      child: Container(
        padding: const EdgeInsets.fromLTRB(20, 14, 20, 12),
        decoration: BoxDecoration(border: Border(top: BorderSide(color: theme.dividerTheme.color ?? theme.dividerColor))),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              children: [
                Expanded(child: Text('Sous-total (${cart.itemsCount} article${cart.itemsCount > 1 ? 's' : ''})', style: theme.textTheme.bodyLarge)),
                const SizedBox(width: 12),
                SoftSwitch(child: Text(cart.subtotal.format(), key: ValueKey(cart.subtotal.format()), style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700))),
              ],
            ),
            const SizedBox(height: 4),
            Align(
              alignment: Alignment.centerLeft,
              child: Text('Livraison et réductions calculées à l’étape suivante.', style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
            ),
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: cart.canCheckout ? () => context.push('/checkout') : null,
                child: Text(cart.canCheckout ? 'Commander' : 'Corrigez votre panier pour commander'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
