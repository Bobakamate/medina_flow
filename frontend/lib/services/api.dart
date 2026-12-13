import 'dart:convert';

import 'package:flutter/services.dart' show rootBundle;
import 'package:latlong2/latlong.dart';

import '../modeles.dart';
import 'graphe.dart';

/// Ce que l'application demande au serveur. Une méthode par adresse de l'API.
///
/// Aujourd'hui : [ApiFictive] répond avec les fichiers du dossier assets/donnees.
/// Plus tard : écrire une classe ApiHttp qui appelle le backend FastAPI,
/// puis changer la ligne `final Api api = ...` en bas de ce fichier. Les écrans ne changent pas.
abstract class Api {
  /// GET /api/lieux?q=
  Future<List<Lieu>> lieux(String q);

  /// GET /api/arrets
  Future<List<Station>> arrets();

  /// GET /api/stations
  Future<List<Station>> stations();

  /// GET /api/stations/proches?lat=&lon=&type=&n=
  Future<List<Station>> stationsProches(LatLng position, {String? type, int n = 3});

  /// GET /api/itineraire?dep=&arr=&mode=
  Future<Itineraire?> itineraire(LatLng depart, LatLng arrivee, String mode);

  /// GET /api/trafic?creneau=
  Future<List<ArcTrafic>> trafic(String creneau);

  /// GET /api/points-comptage
  Future<List<PointComptage>> pointsComptage();

  /// GET /api/indicateurs (gestionnaire)
  Future<Indicateurs> indicateurs();

  /// POST /api/signalements
  Future<void> envoyerSignalement({required String type, required LatLng position, String commentaire = ''});

  /// POST /api/auth/connexion. Renvoie true si la connexion réussit.
  Future<bool> connexion(String email, String motDePasse);
}

/// Réponses de démonstration, sans serveur.
/// Données réelles du projet : graphe, arrêts, stations, lieux (OpenStreetMap), charge théorique.
class ApiFictive implements Api {
  static const vitessePiedKmH = 5.0;
  static const vitesseVoitureKmH = 20.0; // hypothèse du groupe
  static const _distance = Distance();

  Graphe? _graphe;
  List<Lieu>? _lieux;
  List<Station>? _arrets;
  List<Station>? _stations;

  Future<dynamic> _lire(String fichier) async => jsonDecode(await rootBundle.loadString('assets/donnees/$fichier'));

  Future<Graphe> _chargerGraphe() async => _graphe ??= Graphe.depuisJson(await _lire('graphe.json'));

  String _sansAccents(String s) {
    const avec = 'àâäéèêëîïôöùûüç';
    const sans = 'aaaeeeeiioouuuc';
    var r = s.toLowerCase();
    for (var i = 0; i < avec.length; i++) {
      r = r.replaceAll(avec[i], sans[i]);
    }
    return r;
  }

  @override
  Future<List<Lieu>> lieux(String q) async {
    _lieux ??= (await _lire('lieux.json') as List).map((j) => Lieu.depuisJson(j)).toList();
    final texte = _sansAccents(q.trim());
    if (texte.isEmpty) return _lieux!.take(5).toList(); // les carrefours de l'étude
    return _lieux!.where((l) => _sansAccents(l.nom).contains(texte)).take(30).toList();
  }

  @override
  Future<List<Station>> arrets() async =>
      _arrets ??= ((await _lire('arrets.json'))['features'] as List).map((f) => Station.depuisGeoJson(f, 'bus')).toList();

  @override
  Future<List<Station>> stations() async =>
      _stations ??= ((await _lire('stations.json'))['features'] as List).map((f) => Station.depuisGeoJson(f, 'taxi')).toList();

  @override
  Future<List<Station>> stationsProches(LatLng position, {String? type, int n = 3}) async {
    final toutes = <Station>[
      if (type == null || type == 'taxi') ...await stations(),
      if (type == null || type == 'bus') ...await arrets(),
    ];
    final avecDistance = toutes.map((s) => s.avecDistance(_distance.as(LengthUnit.Meter, position, s.position).round())).toList()
      ..sort((a, b) => a.distanceM!.compareTo(b.distanceM!));
    return avecDistance.take(n).toList();
  }

  @override
  Future<Itineraire?> itineraire(LatLng depart, LatLng arrivee, String mode) async {
    final g = await _chargerGraphe();
    final a = g.noeudLePlusProche(depart);
    final b = g.noeudLePlusProche(arrivee);
    // En voiture, on respecte les sens uniques. Environ 2,5 % des nœuds ne sont pas joignables ainsi
    // (réseau coupé à la limite de la zone) : dans ce cas on calcule sans les sens, plutôt que de ne rien proposer.
    final chemin = g.plusCourtChemin(a, b, respecterSens: mode == 'voiture') ?? g.plusCourtChemin(a, b, respecterSens: false);
    if (chemin == null) return null;
    final vitesse = mode == 'voiture' ? vitesseVoitureKmH : vitessePiedKmH;
    final distance = chemin.longueurM + g.distanceAuNoeud(depart, a).round() + g.distanceAuNoeud(arrivee, b).round();
    return Itineraire(
      mode: mode,
      distanceM: distance,
      dureeMin: (distance / 1000 / vitesse * 60).ceil().clamp(1, 999),
      trace: [depart, ...chemin.trace, arrivee],
    );
  }

  @override
  Future<List<ArcTrafic>> trafic(String creneau) async {
    // Tant que les comptages ne sont pas saisis, la charge est la même pour tous les créneaux.
    final g = await _chargerGraphe();
    return [
      for (final a in g.arcs)
        if (a.niveau > 0) ArcTrafic(points: a.trace, niveau: a.niveau, chargePct: a.chargePct),
    ];
  }

  @override
  Future<List<PointComptage>> pointsComptage() async =>
      (await _lire('points_comptage.json') as List).map((j) => PointComptage.depuisJson(j)).toList();

  @override
  Future<Indicateurs> indicateurs() async => Indicateurs.depuisJson(await _lire('indicateurs.json'));

  @override
  Future<void> envoyerSignalement({required String type, required LatLng position, String commentaire = ''}) async {
    await Future<void>.delayed(const Duration(milliseconds: 500)); // rien n'est envoyé en démonstration
  }

  @override
  Future<bool> connexion(String email, String motDePasse) async {
    await Future<void>.delayed(const Duration(milliseconds: 400));
    return email.contains('@') && motDePasse.isNotEmpty; // démonstration : aucun vrai contrôle
  }
}

/// Le point d'accès unique aux données, utilisé par tous les écrans.
final Api api = ApiFictive();
