import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:geolocator/geolocator.dart';
import 'package:latlong2/latlong.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/api_exception.dart';
import '../../core/config.dart';
import '../../cubits/auth/auth_cubit.dart';
import '../../data/models/shipping.dart';
import '../../data/repositories/shipping_repository.dart';
import '../widgets/states.dart';

/// Nouvelle adresse de livraison ; renvoie l'adresse créée à l'écran précédent.
class AddressFormPage extends StatefulWidget {
  const AddressFormPage({super.key});

  @override
  State<AddressFormPage> createState() => _AddressFormPageState();
}

class _AddressFormPageState extends State<AddressFormPage> {
  final _form = GlobalKey<FormState>();
  late final TextEditingController _name;
  late final TextEditingController _phone;
  final _street = TextEditingController();
  final _neighborhood = TextEditingController();
  final _landmark = TextEditingController();
  final _label = TextEditingController();
  List<DeliveryZone>? _zones;
  int? _zoneId;
  LatLng? _position;
  bool _saving = false;
  String? _loadError;
  ApiException? _error;

  @override
  void initState() {
    super.initState();
    final user = context.read<AuthCubit>().state.user;
    _name = TextEditingController(text: user?.fullName ?? '');
    _phone = TextEditingController(text: (user?.phone.isNotEmpty ?? false) ? user!.phone : '+243');
    _loadZones();
  }

  Future<void> _loadZones() async {
    setState(() => _loadError = null);
    try {
      final zones = await context.read<ShippingRepository>().zones();
      setState(() => _zones = zones);
    } on ApiException catch (error) {
      setState(() => _loadError = error.message);
    }
  }

  @override
  void dispose() {
    for (final c in [_name, _phone, _street, _neighborhood, _landmark, _label]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final address = await context.read<ShippingRepository>().createAddress(
            fullName: _name.text,
            phone: _phone.text,
            zoneId: _zoneId!,
            street: _street.text,
            neighborhood: _neighborhood.text,
            landmark: _landmark.text,
            label: _label.text,
            latitude: _position?.latitude,
            longitude: _position?.longitude,
          );
      if (mounted) context.pop(address);
    } on ApiException catch (error) {
      setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  String? _required(String? v) => (v == null || v.trim().isEmpty) ? 'Champ obligatoire.' : null;

  @override
  Widget build(BuildContext context) {
    final zones = _zones;
    return Scaffold(
      appBar: AppBar(title: const Text('Nouvelle adresse')),
      body: _loadError != null
          ? ErrorView(message: _loadError!, onRetry: _loadZones)
          : zones == null
              ? const LoadingView()
              : Form(
                  key: _form,
                  child: ListView(
                    padding: const EdgeInsets.all(20),
                    children: [
                      TextFormField(controller: _name, decoration: InputDecoration(labelText: 'Destinataire', errorText: _error?.fieldError('full_name')), validator: _required),
                      const SizedBox(height: 16),
                      TextFormField(controller: _phone, keyboardType: TextInputType.phone, decoration: InputDecoration(labelText: 'Téléphone', helperText: 'Le livreur vous appellera à ce numéro.', errorText: _error?.fieldError('phone')), validator: _required),
                      const SizedBox(height: 16),
                      DropdownButtonFormField<int>(
                        initialValue: _zoneId,
                        isExpanded: true,
                        decoration: InputDecoration(labelText: 'Commune / zone', errorText: _error?.fieldError('zone')),
                        items: [for (final z in zones) DropdownMenuItem(value: z.id, child: Text('${z.label} — ${z.fee.format()}'))],
                        onChanged: (v) => setState(() => _zoneId = v),
                        validator: (v) => v == null ? 'Choisissez votre zone.' : null,
                      ),
                      const SizedBox(height: 16),
                      TextFormField(controller: _street, decoration: InputDecoration(labelText: 'Avenue / rue et numéro', errorText: _error?.fieldError('street')), validator: _required),
                      const SizedBox(height: 16),
                      TextFormField(controller: _neighborhood, decoration: const InputDecoration(labelText: 'Quartier (facultatif)')),
                      const SizedBox(height: 16),
                      TextFormField(controller: _landmark, maxLines: 2, decoration: const InputDecoration(labelText: 'Point de repère (facultatif)', hintText: 'Ex. : en face de l’église, près du marché…')),
                      const SizedBox(height: 16),
                      TextFormField(controller: _label, decoration: const InputDecoration(labelText: 'Nom de l’adresse (facultatif)', hintText: 'Maison, Bureau…')),
                      const SizedBox(height: 24),
                      _LocationPicker(position: _position, onChanged: (p) => setState(() => _position = p)),
                      if (_error?.fieldError('latitude') != null)
                        Padding(
                          padding: const EdgeInsets.only(top: 8),
                          child: Text(_error!.fieldError('latitude')!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
                        ),
                      if (_error != null && _error!.fieldErrors.isEmpty) ...[
                        const SizedBox(height: 16),
                        Text(_error!.message, style: TextStyle(color: Theme.of(context).colorScheme.error)),
                      ],
                      const SizedBox(height: 28),
                      FilledButton(onPressed: _saving ? null : _save, child: Text(_saving ? 'Enregistrement…' : 'Enregistrer l’adresse')),
                    ],
                  ),
                ),
    );
  }
}


/// Position de livraison : GPS du téléphone ou repère placé sur la carte (facultatif).
class _LocationPicker extends StatefulWidget {
  const _LocationPicker({required this.position, required this.onChanged});

  final LatLng? position;
  final ValueChanged<LatLng?> onChanged;

  @override
  State<_LocationPicker> createState() => _LocationPickerState();
}

class _LocationPickerState extends State<_LocationPicker> {
  final _map = MapController();
  bool _locating = false;
  String? _message;

  static final _center = LatLng(AppConfig.shopMapCenter.latitude, AppConfig.shopMapCenter.longitude);

  Future<void> _useCurrentPosition() async {
    setState(() {
      _locating = true;
      _message = null;
    });
    try {
      if (!await Geolocator.isLocationServiceEnabled()) {
        return setState(() => _message = 'Activez la localisation (GPS) du téléphone, ou placez le repère sur la carte.');
      }
      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) permission = await Geolocator.requestPermission();
      if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) {
        return setState(() => _message = 'Autorisation refusée : placez le repère sur la carte à la main.');
      }
      final position = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, timeLimit: Duration(seconds: 20)),
      );
      final point = LatLng(position.latitude, position.longitude);
      widget.onChanged(point);
      _map.move(point, 17);
      setState(() => _message = 'Position trouvée (précision ± ${position.accuracy.round()} m). Ajustez le repère si besoin.');
    } catch (_) {
      setState(() => _message = 'Position introuvable pour le moment. Placez le repère sur la carte.');
    } finally {
      if (mounted) setState(() => _locating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final position = widget.position;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text('Position sur la carte', style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 4),
        Text('Facultatif, mais très utile au livreur. Touchez la carte pour placer le repère sur votre porte.',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
        const SizedBox(height: 12),
        OutlinedButton.icon(
          onPressed: _locating ? null : _useCurrentPosition,
          icon: _locating ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.my_location),
          label: const Text('Utiliser ma position actuelle'),
        ),
        const SizedBox(height: 12),
        ClipRRect(
          borderRadius: BorderRadius.circular(16),
          child: SizedBox(
            height: 260,
            child: FlutterMap(
              mapController: _map,
              options: MapOptions(
                initialCenter: position ?? _center,
                initialZoom: position == null ? 13 : 17,
                onTap: (_, point) => widget.onChanged(point),
              ),
              children: [
                TileLayer(urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', userAgentPackageName: 'cd.dsjpo.app'),
                if (position != null)
                  MarkerLayer(markers: [
                    Marker(
                      point: position,
                      width: 44,
                      height: 44,
                      alignment: Alignment.topCenter,
                      child: Icon(Icons.location_on, size: 44, color: theme.colorScheme.secondary),
                    ),
                  ]),
                const SimpleAttributionWidget(source: Text('OpenStreetMap')),
              ],
            ),
          ),
        ),
        if (_message != null) ...[
          const SizedBox(height: 8),
          Text(_message!, style: theme.textTheme.bodySmall),
        ],
        if (position != null)
          Row(children: [
            Icon(Icons.check_circle, size: 18, color: theme.colorScheme.primary),
            const SizedBox(width: 6),
            Expanded(child: Text('Position enregistrée : ${position.latitude.toStringAsFixed(5)}, ${position.longitude.toStringAsFixed(5)}', style: theme.textTheme.bodySmall)),
            TextButton(onPressed: () => widget.onChanged(null), child: const Text('Retirer')),
          ]),
      ],
    );
  }
}
