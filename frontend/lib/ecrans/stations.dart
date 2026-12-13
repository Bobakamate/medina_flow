import 'package:flutter/material.dart';

import '../modeles.dart';
import '../outils.dart';
import '../services/api.dart';
import '../services/position.dart';
import '../theme.dart';
import 'destination.dart';

/// Écran 4 : les stations de taxi et les arrêts de bus les plus proches.
class OngletStations extends StatefulWidget {
  final PositionUsager position;
  const OngletStations({super.key, required this.position});

  @override
  State<OngletStations> createState() => _OngletStationsState();
}

class _OngletStationsState extends State<OngletStations> {
  String? _type; // null = tout
  List<Station>? _liste;

  @override
  void initState() {
    super.initState();
    _charger();
  }

  Future<void> _charger() async {
    setState(() => _liste = null);
    final r = await api.stationsProches(widget.position.point, type: _type, n: 12);
    if (mounted) setState(() => _liste = r);
  }

  @override
  Widget build(BuildContext context) {
    final liste = _liste;
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
          child: SizedBox(
            width: double.infinity,
            child: SegmentedButton<String?>(
              showSelectedIcon: false,
              segments: const [
                ButtonSegment(value: null, label: Text('Tout')),
                ButtonSegment(value: 'taxi', label: Text('Taxis')),
                ButtonSegment(value: 'bus', label: Text('Bus')),
              ],
              selected: {_type},
              onSelectionChanged: (s) {
                _type = s.first;
                _charger();
              },
            ),
          ),
        ),
        Expanded(
          child: liste == null
              ? const Center(child: CircularProgressIndicator())
              : ListView.builder(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  itemCount: liste.length,
                  itemBuilder: (_, i) {
                    final s = liste[i];
                    final taxi = s.type == 'taxi';
                    return Card(
                      elevation: 0,
                      margin: const EdgeInsets.only(bottom: 8),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12), side: const BorderSide(color: Couleurs.grisClair, width: 1.5)),
                      child: ListTile(
                        leading: CircleAvatar(
                          backgroundColor: taxi ? Couleurs.orange : Couleurs.noir,
                          foregroundColor: taxi ? Couleurs.noir : Colors.white,
                          child: Icon(taxi ? Icons.local_taxi : Icons.directions_bus, size: 20),
                        ),
                        title: Text(s.nom, style: const TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: Text(taxi ? 'taxi' : 'bus${s.lignes.isEmpty ? '' : ' · ${s.lignes.join(', ')}'}'),
                        trailing: Text(texteDistance(s.distanceM!), style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
                        onTap: () => Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (_) => Destination(depart: widget.position, arrivee: Lieu(id: s.id, nom: s.nom, categorie: s.type, position: s.position)),
                          ),
                        ),
                      ),
                    );
                  },
                ),
        ),
      ],
    );
  }
}
