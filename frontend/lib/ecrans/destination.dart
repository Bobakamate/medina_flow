import 'package:flutter/material.dart';

import '../modeles.dart';
import '../outils.dart';
import '../services/api.dart';
import '../services/position.dart';
import '../theme.dart';
import 'itineraire.dart';

/// Écran 2 : les moyens de transport possibles vers la destination.
class Destination extends StatefulWidget {
  final PositionUsager depart;
  final Lieu arrivee;
  const Destination({super.key, required this.depart, required this.arrivee});

  @override
  State<Destination> createState() => _DestinationState();
}

class _DestinationState extends State<Destination> {
  bool _charge = false;
  Itineraire? _pied;
  Itineraire? _voiture;
  Station? _taxi;
  Station? _bus;

  @override
  void initState() {
    super.initState();
    _charger();
  }

  Future<void> _charger() async {
    final d = widget.depart.point;
    final a = widget.arrivee.position;
    final pied = await api.itineraire(d, a, 'pied');
    final voiture = await api.itineraire(d, a, 'voiture');
    final taxi = await api.stationsProches(d, type: 'taxi', n: 1);
    final bus = await api.stationsProches(d, type: 'bus', n: 1);
    if (!mounted) return;
    setState(() {
      _pied = pied;
      _voiture = voiture;
      _taxi = taxi.firstOrNull;
      _bus = bus.firstOrNull;
      _charge = true;
    });
  }

  void _voir(Itineraire it, String titre) {
    Navigator.push(context, MaterialPageRoute(builder: (_) => EcranItineraire(itineraire: it, titre: titre, depart: 'Ma position', arrivee: widget.arrivee.nom)));
  }

  @override
  Widget build(BuildContext context) {
    final pied = _pied, voiture = _voiture, taxi = _taxi, bus = _bus;
    return Scaffold(
      appBar: AppBar(title: const Text('Destination')),
      body: !_charge
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Container(
                  decoration: BoxDecoration(border: Border.all(color: Couleurs.noir, width: 1.5), borderRadius: BorderRadius.circular(12)),
                  child: Column(
                    children: [
                      ListTile(dense: true, leading: const Icon(Icons.circle, size: 14, color: Couleurs.bleuPosition), title: Text(widget.depart.reelle ? 'Ma position' : 'Ma position · Grand Socco')),
                      const Divider(height: 1),
                      ListTile(dense: true, leading: const Icon(Icons.circle, size: 14, color: Couleurs.noir), title: Text(widget.arrivee.nom)),
                    ],
                  ),
                ),
                const SizedBox(height: 20),
                const Text('MOYENS DE TRANSPORT', style: TextStyle(fontSize: 12, color: Couleurs.gris, fontWeight: FontWeight.w700, letterSpacing: 0.5)),
                const SizedBox(height: 8),
                if (pied == null)
                  const Padding(padding: EdgeInsets.all(12), child: Text('Aucun chemin trouvé vers cette destination dans la zone d\'étude.'))
                else
                  _CarteMode(icone: Icons.directions_walk, titre: 'À pied', detail: texteDistance(pied.distanceM), valeur: '${pied.dureeMin} min', onTap: () => _voir(pied, 'Itinéraire à pied')),
                if (voiture != null)
                  _CarteMode(
                    icone: Icons.local_taxi,
                    titre: 'Petit taxi',
                    detail: taxi == null ? texteDistance(voiture.distanceM) : 'station « ${taxi.nom} » à ${texteDistance(taxi.distanceM!)}',
                    valeur: '≈ ${voiture.dureeMin} min',
                    onTap: () => _voir(voiture, 'Itinéraire en taxi'),
                  ),
                if (bus != null)
                  _CarteMode(
                    icone: Icons.directions_bus,
                    titre: 'Bus',
                    detail: 'arrêt « ${bus.nom} » à ${texteDistance(bus.distanceM!)}${bus.lignes.isEmpty ? '' : ' · ${bus.lignes.join(', ')}'}',
                    valeur: 'arrêt',
                    onTap: null,
                  ),
                const SizedBox(height: 10),
                const Text(
                  'À pied : 5 km/h. En taxi : 20 km/h, sans tenir compte du trafic pour l\'instant. '
                  'Pour le bus, l\'application indique l\'arrêt le plus proche ; elle ne vérifie pas encore que ses lignes vont à la destination.',
                  style: TextStyle(fontSize: 12, color: Couleurs.gris, height: 1.4),
                ),
              ],
            ),
    );
  }
}

class _CarteMode extends StatelessWidget {
  final IconData icone;
  final String titre;
  final String detail;
  final String valeur;
  final VoidCallback? onTap;
  const _CarteMode({required this.icone, required this.titre, required this.detail, required this.valeur, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return Card(
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 10),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12), side: const BorderSide(color: Couleurs.grisClair, width: 1.5)),
      child: ListTile(
        onTap: onTap,
        leading: CircleAvatar(backgroundColor: Couleurs.noir, foregroundColor: Colors.white, child: Icon(icone, size: 20)),
        title: Text(titre, style: const TextStyle(fontWeight: FontWeight.w700)),
        subtitle: Text(detail),
        trailing: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(valeur, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
            if (onTap != null) const Icon(Icons.chevron_right),
          ],
        ),
      ),
    );
  }
}
