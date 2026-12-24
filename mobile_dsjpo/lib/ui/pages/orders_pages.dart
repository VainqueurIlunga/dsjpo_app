import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:intl/intl.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../cubits/orders/orders_cubit.dart';
import '../../cubits/status.dart';
import '../../data/models/order.dart';
import '../../data/repositories/order_repository.dart';
import '../widgets/states.dart';

final _date = DateFormat('d MMM yyyy à HH:mm', 'fr');

/// Couleur d'un statut : orange = action attendue, bleu = en cours, vert = terminé.
(Color, Color) statusColors(BuildContext context, String status) {
  final scheme = Theme.of(context).colorScheme;
  return switch (status) {
    'pending' => (scheme.secondary.withValues(alpha: 0.16), scheme.onSurface),
    'delivered' => (Colors.green.withValues(alpha: 0.15), Colors.green.shade800),
    'cancelled' => (scheme.surfaceContainerHighest, scheme.onSurfaceVariant),
    _ => (scheme.primary.withValues(alpha: 0.12), scheme.primary),
  };
}

class StatusChip extends StatelessWidget {
  const StatusChip({super.key, required this.status, required this.label});

  final String status;
  final String label;

  @override
  Widget build(BuildContext context) {
    final (background, foreground) = statusColors(context, status);
    return DecoratedBox(
      decoration: BoxDecoration(color: background, borderRadius: BorderRadius.circular(999)),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        child: Text(label, style: TextStyle(color: foreground, fontWeight: FontWeight.w600, fontSize: 12)),
      ),
    );
  }
}

class OrdersPage extends StatelessWidget {
  const OrdersPage({super.key});

  @override
  Widget build(BuildContext context) {
    return BlocProvider(
      create: (context) => OrdersCubit(context.read<OrderRepository>())..load(),
      child: Scaffold(
        appBar: AppBar(title: const Text('Mes commandes')),
        body: BlocBuilder<OrdersCubit, OrdersState>(
          builder: (context, state) => switch (state.status) {
            Status.initial || Status.loading => const LoadingView(),
            Status.failure => ErrorView(message: state.error ?? '', onRetry: () => context.read<OrdersCubit>().load()),
            Status.ready when state.orders.isEmpty => MessageView(
                icon: Icons.receipt_long_outlined,
                title: 'Aucune commande pour l’instant',
                actionLabel: 'Découvrir la boutique',
                onAction: () => context.go('/shop'),
              ),
            Status.ready => RefreshIndicator(
                onRefresh: () => context.read<OrdersCubit>().load(),
                child: ListView.separated(
                  padding: const EdgeInsets.all(20),
                  itemCount: state.orders.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 12),
                  itemBuilder: (context, i) {
                    final order = state.orders[i];
                    return Card(
                      child: ListTile(
                        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                        title: Text(order.reference, style: const TextStyle(fontWeight: FontWeight.w600)),
                        subtitle: Padding(
                          padding: const EdgeInsets.only(top: 6),
                          child: Wrap(spacing: 8, runSpacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
                            StatusChip(status: order.status, label: order.statusLabel),
                            Text('${_date.format(order.createdAt)} · ${order.itemsCount} article${order.itemsCount > 1 ? 's' : ''}'),
                          ]),
                        ),
                        trailing: Text(order.amountDue.format(), style: const TextStyle(fontWeight: FontWeight.w700)),
                        onTap: () async {
                          await context.push('/orders/${order.reference}');
                          if (context.mounted) context.read<OrdersCubit>().load();
                        },
                      ),
                    );
                  },
                ),
              ),
          },
        ),
      ),
    );
  }
}

class OrderPage extends StatelessWidget {
  const OrderPage({super.key, required this.reference, this.initial, this.justPlaced = false});

  final String reference;
  final OrderDetail? initial;
  final bool justPlaced;

  @override
  Widget build(BuildContext context) {
    return BlocProvider(
      create: (context) {
        final cubit = OrderDetailCubit(context.read<OrderRepository>(), initial: initial);
        if (initial == null) cubit.load(reference);
        return cubit;
      },
      child: BlocConsumer<OrderDetailCubit, OrderDetailState>(
        listenWhen: (a, b) => b.actionError != null && a.actionError != b.actionError,
        listener: (context, state) => showMessage(context, state.actionError!),
        builder: (context, state) => Scaffold(
          appBar: AppBar(
            title: Text(reference),
            leading: justPlaced ? IconButton(tooltip: 'Fermer', icon: const Icon(Icons.close), onPressed: () => context.go('/shop')) : null,
          ),
          body: switch (state.status) {
            Status.initial || Status.loading => const LoadingView(),
            Status.failure => ErrorView(message: state.error ?? '', onRetry: () => context.read<OrderDetailCubit>().load(reference)),
            Status.ready => RefreshIndicator(
                onRefresh: () => context.read<OrderDetailCubit>().load(reference),
                child: _OrderBody(order: state.order!, busy: state.busy, justPlaced: justPlaced),
              ),
          },
        ),
      ),
    );
  }
}

class _OrderBody extends StatelessWidget {
  const _OrderBody({required this.order, required this.busy, required this.justPlaced});

  final OrderDetail order;
  final bool busy;
  final bool justPlaced;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cubit = context.read<OrderDetailCubit>();
    final payment = order.latestPayment;
    Widget row(String label, String value, {bool bold = false}) => Padding(
          padding: const EdgeInsets.symmetric(vertical: 3),
          child: Row(children: [
            Text(label, style: bold ? const TextStyle(fontWeight: FontWeight.w700) : null),
            const Spacer(),
            Text(value, style: bold ? const TextStyle(fontWeight: FontWeight.w700) : null),
          ]),
        );
    return ListView(
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
      children: [
        if (justPlaced) ...[
          Card(
            color: theme.colorScheme.primary.withValues(alpha: 0.08),
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Row(children: [
                Icon(Icons.check_circle, color: theme.colorScheme.primary, size: 32),
                const SizedBox(width: 14),
                Expanded(child: Text('Merci ! Votre commande est enregistrée.', style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600))),
              ]),
            ),
          ),
          const SizedBox(height: 20),
        ],
        Wrap(spacing: 8, runSpacing: 8, children: [
          StatusChip(status: order.status, label: order.statusLabel),
          StatusChip(status: order.isPaid ? 'delivered' : 'cancelled', label: order.paymentStatusLabel),
        ]),
        const SizedBox(height: 8),
        Text('Commandée le ${_date.format(order.createdAt)}', style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
        if (payment != null && order.paymentStatus == 'unpaid' && order.status != 'cancelled') ...[
          const SizedBox(height: 20),
          _PaymentCard(order: order, payment: payment, busy: busy),
        ],
        const SizedBox(height: 24),
        Text('Suivi', style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        for (final step in order.history)
          ListTile(
            dense: true,
            contentPadding: EdgeInsets.zero,
            leading: Icon(Icons.circle, size: 10, color: theme.colorScheme.primary),
            minLeadingWidth: 16,
            title: Text(step.label),
            trailing: Text(_date.format(step.at), style: theme.textTheme.bodySmall),
          ),
        const SizedBox(height: 16),
        Text(order.deliveryMethodLabel, style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        Text('${order.recipientName} · ${order.recipientPhone}'),
        Text(order.shippingAddress, style: TextStyle(color: theme.colorScheme.onSurfaceVariant)),
        if (order.shippingLandmark.isNotEmpty) Text('Repère : ${order.shippingLandmark}', style: TextStyle(color: theme.colorScheme.onSurfaceVariant)),
        const SizedBox(height: 24),
        Text('Articles', style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        for (final line in order.lines)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 6),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Expanded(
                child: Text.rich(TextSpan(children: [
                  TextSpan(text: '${line.quantity} × ${line.productName}', style: const TextStyle(fontWeight: FontWeight.w500)),
                  if (line.variantLabel.isNotEmpty) TextSpan(text: '\n${line.variantLabel}', style: TextStyle(color: theme.colorScheme.onSurfaceVariant)),
                ])),
              ),
              Text(line.lineTotal.format()),
            ]),
          ),
        const Divider(height: 28),
        row('Sous-total', order.subtotal.format()),
        if (order.discount.amount > 0) row('Réduction', '− ${order.discount.format()}'),
        row('Livraison', order.shippingFee.amount == 0 ? 'Gratuite' : order.shippingFee.format()),
        row('Total', order.total.format(), bold: true),
        if (order.amountDue.currency != order.total.currency) row('À payer', order.amountDue.format(), bold: true),
        if (order.canCancel) ...[
          const SizedBox(height: 28),
          OutlinedButton(
            style: OutlinedButton.styleFrom(foregroundColor: theme.colorScheme.error, side: BorderSide(color: theme.colorScheme.error)),
            onPressed: busy
                ? null
                : () async {
                    final confirmed = await showDialog<bool>(
                      context: context,
                      builder: (dialogContext) => AlertDialog(
                        title: const Text('Annuler la commande ?'),
                        content: const Text('Les articles seront remis en vente.'),
                        actions: [
                          TextButton(onPressed: () => Navigator.pop(dialogContext, false), child: const Text('Garder')),
                          TextButton(onPressed: () => Navigator.pop(dialogContext, true), child: const Text('Annuler la commande')),
                        ],
                      ),
                    );
                    if (confirmed ?? false) cubit.cancel();
                  },
            child: const Text('Annuler la commande'),
          ),
        ],
      ],
    );
  }
}

class _PaymentCard extends StatelessWidget {
  const _PaymentCard({required this.order, required this.payment, required this.busy});

  final OrderDetail order;
  final Payment payment;
  final bool busy;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cubit = context.read<OrderDetailCubit>();
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(payment.methodLabel, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
            const SizedBox(height: 4),
            Text('${payment.statusLabel} · ${payment.amount.format()}', style: TextStyle(color: theme.colorScheme.onSurfaceVariant)),
            if (payment.requiresProof)
              _MobileMoneyBlock(order: order, payment: payment, busy: busy)
            else if (payment.instructions.isNotEmpty) ...[
              const SizedBox(height: 10),
              Text(payment.instructions),
            ],
            if (payment.failureReason.isNotEmpty) ...[
              const SizedBox(height: 10),
              Text(payment.failureReason, style: TextStyle(color: theme.colorScheme.error)),
            ],
            if (payment.isPending && payment.checkoutUrl.isNotEmpty) ...[
              const SizedBox(height: 14),
              FilledButton(
                onPressed: () => launchUrl(Uri.parse(payment.checkoutUrl), mode: LaunchMode.externalApplication),
                child: const Text('Payer maintenant'),
              ),
            ],
            if (order.status == 'pending' && payment.isPending && !payment.requiresProof) ...[
              const SizedBox(height: 8),
              TextButton.icon(
                icon: const Icon(Icons.refresh),
                label: const Text('J’ai payé : actualiser'),
                onPressed: busy ? null : () => cubit.load(order.reference),
              ),
            ],
            if (order.canRetryPayment) ...[
              const SizedBox(height: 14),
              FilledButton(onPressed: busy ? null : () => cubit.pay(payment.method), child: const Text('Réessayer le paiement')),
            ],
          ],
        ),
      ),
    );
  }
}


/// Paiement Mobile Money avec capture : numéros DSJPO, état de la preuve, envoi.
class _MobileMoneyBlock extends StatelessWidget {
  const _MobileMoneyBlock({required this.order, required this.payment, required this.busy});

  final OrderDetail order;
  final Payment payment;
  final bool busy;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final proof = payment.latestProof;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 12),
        Text.rich(TextSpan(children: [
          const TextSpan(text: 'Envoyez '),
          TextSpan(text: payment.amount.format(), style: const TextStyle(fontWeight: FontWeight.w800)),
          const TextSpan(text: ' à l’un de ces numéros, avec '),
          TextSpan(text: order.reference, style: const TextStyle(fontWeight: FontWeight.w800)),
          const TextSpan(text: ' en motif :'),
        ])),
        const SizedBox(height: 12),
        for (final account in payment.accounts)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Material(
              color: theme.colorScheme.surface,
              borderRadius: BorderRadius.circular(14),
              child: ListTile(
                title: Text(account.operatorLabel, style: const TextStyle(fontWeight: FontWeight.w700)),
                subtitle: Text(account.accountName),
                trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                  Text(account.number, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w800, letterSpacing: 0.5)),
                  IconButton(
                    tooltip: 'Copier le numéro',
                    icon: const Icon(Icons.copy_rounded, size: 20),
                    onPressed: () {
                      Clipboard.setData(ClipboardData(text: account.number));
                      showMessage(context, 'Numéro copié');
                    },
                  ),
                ]),
              ),
            ),
          ),
        if (proof != null && proof.inReview)
          _Notice(icon: Icons.hourglass_top_rounded, color: theme.colorScheme.secondary, text: 'Preuve envoyée : DSJPO vérifie votre paiement.'),
        if (proof != null && proof.rejected)
          _Notice(icon: Icons.error_outline, color: theme.colorScheme.error, text: 'Preuve refusée : ${proof.rejectionReason}. Vous pouvez en envoyer une nouvelle.'),
        if (order.awaitsProof) ...[
          const SizedBox(height: 8),
          FilledButton.icon(
            onPressed: busy ? null : () => _openForm(context),
            icon: const Icon(Icons.upload_rounded),
            label: const Text('Envoyer la capture du paiement'),
          ),
        ],
      ],
    );
  }

  void _openForm(BuildContext context) {
    final cubit = context.read<OrderDetailCubit>();
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => BlocProvider.value(value: cubit, child: const _ProofForm()),
    );
  }
}

class _Notice extends StatelessWidget {
  const _Notice({required this.icon, required this.color, required this.text});

  final IconData icon;
  final Color color;
  final String text;

  @override
  Widget build(BuildContext context) => Container(
        margin: const EdgeInsets.only(top: 8),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(color: color.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(12)),
        child: Row(children: [Icon(icon, color: color), const SizedBox(width: 10), Expanded(child: Text(text, style: const TextStyle(fontWeight: FontWeight.w600)))]),
      );
}

class _ProofForm extends StatefulWidget {
  const _ProofForm();

  @override
  State<_ProofForm> createState() => _ProofFormState();
}

class _ProofFormState extends State<_ProofForm> {
  final _form = GlobalKey<FormState>();
  final _reference = TextEditingController();
  final _phone = TextEditingController();
  String _operator = mobileMoneyOperators.keys.first;
  XFile? _image;
  List<int>? _bytes;
  bool _sending = false;

  @override
  void dispose() {
    _reference.dispose();
    _phone.dispose();
    super.dispose();
  }

  Future<void> _pick() async {
    // Image réduite avant l'envoi : plus rapide sur une connexion mobile.
    final image = await ImagePicker().pickImage(source: ImageSource.gallery, maxWidth: 1600, imageQuality: 85);
    if (image == null) return;
    final bytes = await image.readAsBytes();
    setState(() {
      _image = image;
      _bytes = bytes;
    });
  }

  Future<void> _send() async {
    if (!_form.currentState!.validate()) return;
    if (_bytes == null) {
      showMessage(context, 'Choisissez la capture du paiement.');
      return;
    }
    setState(() => _sending = true);
    final ok = await context.read<OrderDetailCubit>().submitProof(
          operator: _operator,
          transactionReference: _reference.text,
          senderPhone: _phone.text,
          bytes: _bytes!,
          filename: _image!.name,
        );
    if (!mounted) return;
    setState(() => _sending = false);
    if (ok) {
      Navigator.of(context).pop();
      showMessage(context, 'Merci ! Votre paiement est en cours de vérification.');
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final error = context.select((OrderDetailCubit c) => c.state.actionError);
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.viewInsetsOf(context).bottom + 24),
      child: Form(
        key: _form,
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Preuve de paiement', style: theme.textTheme.titleLarge),
              const SizedBox(height: 6),
              Text('Seule l’équipe DSJPO verra cette capture.', style: TextStyle(color: theme.colorScheme.onSurfaceVariant)),
              const SizedBox(height: 18),
              DropdownButtonFormField<String>(
                initialValue: _operator,
                decoration: const InputDecoration(labelText: 'Opérateur utilisé'),
                items: [for (final e in mobileMoneyOperators.entries) DropdownMenuItem(value: e.key, child: Text(e.value))],
                onChanged: (v) => setState(() => _operator = v ?? _operator),
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _reference,
                textCapitalization: TextCapitalization.characters,
                decoration: const InputDecoration(labelText: 'Référence de transaction (SMS)', hintText: 'Ex. : MP231118.1532.A12345'),
                validator: (v) => (v == null || v.trim().length < 4) ? 'Indiquez la référence reçue par SMS.' : null,
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _phone,
                keyboardType: TextInputType.phone,
                decoration: const InputDecoration(labelText: 'Numéro qui a payé (facultatif)', hintText: '+243…'),
              ),
              const SizedBox(height: 14),
              OutlinedButton.icon(
                onPressed: _sending ? null : _pick,
                icon: Icon(_image == null ? Icons.photo_library_outlined : Icons.check_circle_outline),
                label: Text(_image == null ? 'Choisir la capture' : 'Capture choisie : ${_image!.name}', overflow: TextOverflow.ellipsis),
              ),
              if (error != null) ...[
                const SizedBox(height: 12),
                Text(error, style: TextStyle(color: theme.colorScheme.error, fontWeight: FontWeight.w600)),
              ],
              const SizedBox(height: 18),
              FilledButton(
                onPressed: _sending ? null : _send,
                child: _sending ? const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2)) : const Text('Envoyer la preuve'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
