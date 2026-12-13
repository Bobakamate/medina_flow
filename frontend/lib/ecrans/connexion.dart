import 'package:flutter/material.dart';

import '../services/api.dart';
import '../theme.dart';
import 'tableau_de_bord.dart';

/// Écran 7 : connexion du gestionnaire.
class Connexion extends StatefulWidget {
  const Connexion({super.key});

  @override
  State<Connexion> createState() => _ConnexionState();
}

class _ConnexionState extends State<Connexion> {
  final _email = TextEditingController();
  final _motDePasse = TextEditingController();
  bool _envoi = false;
  String? _erreur;

  @override
  void dispose() {
    _email.dispose();
    _motDePasse.dispose();
    super.dispose();
  }

  Future<void> _connecter() async {
    setState(() {
      _envoi = true;
      _erreur = null;
    });
    final ok = await api.connexion(_email.text.trim(), _motDePasse.text);
    if (!mounted) return;
    setState(() => _envoi = false);
    if (ok) {
      Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => const TableauDeBord()));
    } else {
      setState(() => _erreur = 'Saisir une adresse e-mail et un mot de passe.');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(28, 20, 28, 28),
        children: [
          Center(
            child: Container(
              width: 76,
              height: 76,
              alignment: Alignment.center,
              decoration: BoxDecoration(color: Couleurs.noir, borderRadius: BorderRadius.circular(18)),
              child: const Icon(Icons.alt_route, color: Couleurs.orange, size: 40),
            ),
          ),
          const SizedBox(height: 18),
          const Text('Espace gestionnaire', textAlign: TextAlign.center, style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
          const Text('Réseau de transport de Tanger-Médina', textAlign: TextAlign.center, style: TextStyle(color: Couleurs.gris)),
          const SizedBox(height: 28),
          TextField(controller: _email, keyboardType: TextInputType.emailAddress, decoration: const InputDecoration(labelText: 'Adresse e-mail')),
          const SizedBox(height: 12),
          TextField(controller: _motDePasse, obscureText: true, decoration: const InputDecoration(labelText: 'Mot de passe')),
          if (_erreur != null) Padding(padding: const EdgeInsets.only(top: 10), child: Text(_erreur!, style: const TextStyle(color: Colors.red))),
          const SizedBox(height: 20),
          FilledButton(onPressed: _envoi ? null : _connecter, child: Text(_envoi ? 'Connexion…' : 'Se connecter')),
          const SizedBox(height: 14),
          const Text('Démonstration : n\'importe quelle adresse et n\'importe quel mot de passe sont acceptés. Le vrai contrôle sera fait par le serveur.',
              textAlign: TextAlign.center, style: TextStyle(fontSize: 12, color: Couleurs.gris, height: 1.4)),
        ],
      ),
    );
  }
}
