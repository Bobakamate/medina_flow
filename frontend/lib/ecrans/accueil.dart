import 'package:flutter/material.dart';

import '../services/position.dart';
import 'carte.dart';
import 'connexion.dart';
import 'signalement.dart';
import 'stations.dart';
import 'trafic.dart';

/// L'écran principal de l'usager : quatre onglets.
class Accueil extends StatefulWidget {
  const Accueil({super.key});

  @override
  State<Accueil> createState() => _AccueilState();
}

class _AccueilState extends State<Accueil> {
  int _onglet = 0;
  PositionUsager? _position;

  @override
  void initState() {
    super.initState();
    positionActuelle().then((p) {
      if (mounted) setState(() => _position = p);
    });
  }

  @override
  Widget build(BuildContext context) {
    final position = _position;
    const titres = ['Medina Flow', 'Stations proches', 'État du trafic', 'Signaler un problème'];
    return Scaffold(
      appBar: AppBar(
        title: Text(titres[_onglet]),
        actions: [
          IconButton(
            tooltip: 'Espace gestionnaire',
            icon: const Icon(Icons.admin_panel_settings_outlined),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const Connexion())),
          ),
        ],
      ),
      body: position == null
          ? const Center(child: CircularProgressIndicator())
          : IndexedStack(
              index: _onglet,
              children: [
                OngletCarte(position: position),
                OngletStations(position: position),
                const OngletTrafic(),
                OngletSignalement(position: position),
              ],
            ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _onglet,
        onDestinationSelected: (i) => setState(() => _onglet = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.map_outlined), selectedIcon: Icon(Icons.map), label: 'Carte'),
          NavigationDestination(icon: Icon(Icons.local_taxi_outlined), selectedIcon: Icon(Icons.local_taxi), label: 'Stations'),
          NavigationDestination(icon: Icon(Icons.traffic_outlined), selectedIcon: Icon(Icons.traffic), label: 'Trafic'),
          NavigationDestination(icon: Icon(Icons.report_outlined), selectedIcon: Icon(Icons.report), label: 'Signaler'),
        ],
      ),
    );
  }
}
