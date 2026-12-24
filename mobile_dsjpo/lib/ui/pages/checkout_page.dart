import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../cubits/auth/auth_cubit.dart';
import '../../cubits/cart/cart_cubit.dart';
import '../../cubits/checkout/checkout_cubit.dart';
import '../../cubits/preferences/preferences_cubit.dart';
import '../../cubits/status.dart';
import '../../data/models/order.dart';
import '../../data/models/shipping.dart';
import '../../data/repositories/order_repository.dart';
import '../../data/repositories/shipping_repository.dart';
import '../widgets/states.dart';

class CheckoutPage extends StatelessWidget {
  const CheckoutPage({super.key});

  @override
  Widget build(BuildContext context) {
    return BlocProvider(
      create: (context) => CheckoutCubit(
        context.read<OrderRepository>(),
        context.read<ShippingRepository>(),
        currency: context.read<PreferencesCubit>().state.currency,
        recipientPhone: context.read<AuthCubit>().state.user?.phone ?? '',
      )..load(),
      child: BlocBuilder<CheckoutCubit, CheckoutState>(
        builder: (context, state) => Scaffold(
          appBar: AppBar(title: const Text('Commande')),
          body: switch (state.status) {
            Status.initial || Status.loading => const LoadingView(),
            Status.failure => ErrorView(message: state.error ?? '', onRetry: () => context.read<CheckoutCubit>().load()),
            Status.ready => _CheckoutForm(state: state),
          },
          bottomNavigationBar: state.status == Status.ready ? _PlaceOrderBar(state: state) : null,
        ),
      ),
    );
  }
}

class _CheckoutForm extends StatelessWidget {
  const _CheckoutForm({required this.state});

  final CheckoutState state;

  @override
  Widget build(BuildContext context) {
    final cubit = context.read<CheckoutCubit>();
    final theme = Theme.of(context);
    return ListView(
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
      children: [
        const _Title('Livraison'),
        SegmentedButton<DeliveryMethod>(
          segments: const [
            ButtonSegment(value: DeliveryMethod.home, label: Text('À domicile'), icon: Icon(Icons.local_shipping_outlined)),
            ButtonSegment(value: DeliveryMethod.pickup, label: Text('Retrait'), icon: Icon(Icons.storefront_outlined)),
          ],
          selected: {state.deliveryMethod},
          onSelectionChanged: (s) => cubit.setDeliveryMethod(s.first),
        ),
        const SizedBox(height: 12),
        if (state.deliveryMethod == DeliveryMethod.home) ...[
          for (final address in state.addresses)
            _ChoiceTile(
              selected: state.addressId == address.id,
              title: address.label.isNotEmpty ? '${address.label} — ${address.fullName}' : address.fullName,
              subtitle: '${address.summary}\n${address.phone}${address.landmark.isNotEmpty ? '\nRepère : ${address.landmark}' : ''}${address.hasPosition ? '\n📍 Position GPS enregistrée' : ''}',
              onTap: () => cubit.selectAddress(address.id),
            ),
          TextButton.icon(
            icon: const Icon(Icons.add),
            label: const Text('Ajouter une adresse'),
            onPressed: () async {
              final address = await context.push<Address>('/account/addresses/new');
              if (address != null) cubit.addressAdded(address);
            },
          ),
        ] else ...[
          if (state.pickupPoints.isEmpty)
            const Text('Aucun point de retrait disponible pour le moment.')
          else
            for (final point in state.pickupPoints)
              _ChoiceTile(
                selected: state.pickupPointId == point.id,
                title: point.name,
                subtitle: '${point.address}, ${point.city}${point.openingHours.isNotEmpty ? '\n${point.openingHours}' : ''}',
                trailing: Text('Gratuit', style: TextStyle(color: theme.colorScheme.primary, fontWeight: FontWeight.w600)),
                onTap: () => cubit.selectPickupPoint(point.id),
              ),
          const SizedBox(height: 8),
          TextFormField(
            initialValue: state.recipientPhone,
            keyboardType: TextInputType.phone,
            decoration: const InputDecoration(labelText: 'Téléphone pour le retrait', helperText: 'Format international, ex. +243812345678'),
            onChanged: cubit.setRecipientPhone,
            onFieldSubmitted: (_) => cubit.refreshQuote(),
          ),
        ],
        const SizedBox(height: 28),
        const _Title('Paiement'),
        Row(
          children: [
            Text('Payer en', style: theme.textTheme.bodyLarge),
            const Spacer(),
            SegmentedButton<String>(
              showSelectedIcon: false,
              segments: const [ButtonSegment(value: 'CDF', label: Text('CDF')), ButtonSegment(value: 'USD', label: Text('USD'))],
              selected: {state.currency},
              onSelectionChanged: (s) => cubit.setCurrency(s.first),
            ),
          ],
        ),
        const SizedBox(height: 12),
        if (state.paymentMethods.isEmpty)
          const Text('Aucun moyen de paiement disponible dans cette monnaie.')
        else
          for (final method in state.paymentMethods)
            _ChoiceTile(
              selected: state.paymentCode == method.code,
              title: method.label,
              subtitle: method.description,
              onTap: () => cubit.selectPayment(method.code),
            ),
        const SizedBox(height: 28),
        const _Title('Code promo'),
        _CouponField(state: state),
        const SizedBox(height: 28),
        const _Title('Récapitulatif'),
        _Summary(state: state),
      ],
    );
  }
}

class _Title extends StatelessWidget {
  const _Title(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Text(text, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
      );
}

class _ChoiceTile extends StatelessWidget {
  const _ChoiceTile({required this.selected, required this.title, this.subtitle = '', this.trailing, required this.onTap});

  final bool selected;
  final String title;
  final String subtitle;
  final Widget? trailing;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Material(
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: BorderSide(color: selected ? scheme.primary : scheme.outlineVariant, width: selected ? 1.6 : 1),
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(selected ? Icons.radio_button_checked : Icons.radio_button_off, color: selected ? scheme.primary : scheme.outline),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(title, style: const TextStyle(fontWeight: FontWeight.w600)),
                      if (subtitle.isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text(subtitle, style: TextStyle(color: scheme.onSurfaceVariant, height: 1.4)),
                      ],
                    ],
                  ),
                ),
                ?trailing,
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _CouponField extends StatefulWidget {
  const _CouponField({required this.state});

  final CheckoutState state;

  @override
  State<_CouponField> createState() => _CouponFieldState();
}

class _CouponFieldState extends State<_CouponField> {
  final _controller = TextEditingController();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final state = widget.state;
    final cubit = context.read<CheckoutCubit>();
    if (state.coupon != null) {
      return Row(
        children: [
          Icon(Icons.local_offer, color: Theme.of(context).colorScheme.secondary),
          const SizedBox(width: 8),
          Expanded(child: Text('Code ${state.coupon} appliqué', style: const TextStyle(fontWeight: FontWeight.w600))),
          TextButton(onPressed: cubit.removeCoupon, child: const Text('Retirer')),
        ],
      );
    }
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          child: TextField(
            controller: _controller,
            textCapitalization: TextCapitalization.characters,
            decoration: InputDecoration(hintText: 'Votre code', errorText: state.couponError, errorMaxLines: 3),
            onSubmitted: (v) => v.trim().isEmpty ? null : cubit.applyCoupon(v),
          ),
        ),
        const SizedBox(width: 12),
        Padding(
          padding: const EdgeInsets.only(top: 2),
          child: OutlinedButton(
            onPressed: state.quoting || !state.deliveryChosen ? null : () => _controller.text.trim().isEmpty ? null : cubit.applyCoupon(_controller.text),
            child: const Text('Appliquer'),
          ),
        ),
      ],
    );
  }
}

class _Summary extends StatelessWidget {
  const _Summary({required this.state});

  final CheckoutState state;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    if (!state.deliveryChosen) {
      return Text('Choisissez un mode de livraison pour voir le total.', style: TextStyle(color: theme.colorScheme.onSurfaceVariant));
    }
    if (state.quoteError != null) {
      return Text(state.quoteError!, style: TextStyle(color: theme.colorScheme.error));
    }
    final quote = state.quote;
    if (quote == null) return const LoadingView();
    Widget row(String label, String value, {bool bold = false, Color? color}) => Padding(
          padding: const EdgeInsets.symmetric(vertical: 4),
          child: Row(children: [
            Text(label, style: bold ? theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700) : theme.textTheme.bodyLarge),
            const Spacer(),
            Text(value, style: (bold ? theme.textTheme.titleMedium : theme.textTheme.bodyLarge)?.copyWith(fontWeight: bold ? FontWeight.w700 : null, color: color)),
          ]),
        );
    return AnimatedOpacity(
      opacity: state.quoting ? 0.4 : 1,
      duration: const Duration(milliseconds: 200),
      child: Column(
        children: [
          row('Sous-total', quote.subtotal.format()),
          if (quote.discount.amount > 0) row('Réduction', '− ${quote.discount.format()}', color: theme.colorScheme.secondary),
          row('Livraison', quote.shippingFee.amount == 0 ? 'Gratuite' : quote.shippingFee.format()),
          const Divider(height: 24),
          row('Total', quote.total.format(), bold: true),
          if (quote.amountDue.currency != quote.total.currency) ...[
            row('À payer en ${quote.amountDue.currency}', quote.amountDue.format(), bold: true, color: theme.colorScheme.primary),
            if (quote.exchangeRate != null)
              Align(
                alignment: Alignment.centerRight,
                child: Text('Taux : 1 USD = ${quote.exchangeRate!.round()} CDF', style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
              ),
          ],
        ],
      ),
    );
  }
}

class _PlaceOrderBar extends StatelessWidget {
  const _PlaceOrderBar({required this.state});

  final CheckoutState state;

  Future<void> _place(BuildContext context) async {
    final order = await context.read<CheckoutCubit>().place();
    if (!context.mounted) return;
    if (order == null) {
      showMessage(context, context.read<CheckoutCubit>().state.error ?? 'La commande n’a pas pu être passée.');
      return;
    }
    context.read<CartCubit>().reset();
    context.go('/orders/${order.reference}?new=1', extra: order);
  }

  @override
  Widget build(BuildContext context) {
    final amount = state.quote?.amountDue.format();
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 8, 20, 12),
        child: FilledButton(
          onPressed: state.canPlace ? () => _place(context) : null,
          child: state.placing
              ? const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2))
              : Text(amount == null ? 'Confirmer la commande' : 'Confirmer · $amount'),
        ),
      ),
    );
  }
}
