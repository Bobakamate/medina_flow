import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';

import '../theme.dart';

/// La carte de base (fond OpenStreetMap), commune à tous les écrans.
/// [couches] : les tracés et les marqueurs à dessiner par-dessus.
class CarteFond extends StatelessWidget {
  final MapController? controleur;
  final LatLng centre;
  final double zoom;
  final CameraFit? cadrage;
  final List<Widget> couches;
  const CarteFond({super.key, this.controleur, this.centre = const LatLng(35.7810, -5.8150), this.zoom = 15, this.cadrage, this.couches = const []});

  @override
  Widget build(BuildContext context) {
    return FlutterMap(
      mapController: controleur,
      options: MapOptions(
        initialCenter: centre,
        initialZoom: zoom,
        initialCameraFit: cadrage,
        minZoom: 11,
        maxZoom: 19,
        interactionOptions: const InteractionOptions(flags: InteractiveFlag.all & ~InteractiveFlag.rotate),
      ),
      children: [
        TileLayer(urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', userAgentPackageName: 'ma.fstt.rxt.medina_flow'),
        ...couches,
        SimpleAttributionLayer(builder: (_) => const Text('© OpenStreetMap', style: TextStyle(fontSize: 11))),
      ],
    );
  }
}

/// Le point bleu de la position de l'usager.
Marker marqueurPosition(LatLng p) => Marker(
      point: p,
      width: 30,
      height: 30,
      child: Container(
        decoration: BoxDecoration(color: Couleurs.bleuPosition.withValues(alpha: 0.2), shape: BoxShape.circle),
        alignment: Alignment.center,
        child: Container(
          width: 15,
          height: 15,
          decoration: BoxDecoration(color: Couleurs.bleuPosition, shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 2.5)),
        ),
      ),
    );

/// Le point noir de la destination.
Marker marqueurDestination(LatLng p) => Marker(
      point: p,
      width: 20,
      height: 20,
      child: Container(decoration: BoxDecoration(color: Couleurs.noir, shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 3))),
    );
