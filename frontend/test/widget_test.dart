import 'package:flutter_test/flutter_test.dart';
import 'package:latlong2/latlong.dart';
import 'package:medina_flow/services/api.dart';

/// Vérifie le calcul d'itinéraire sur les vraies données embarquées.
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const grandSocco = LatLng(35.7843, -5.8131);
  const iberia = LatLng(35.78142, -5.82075);

  test('Grand Socco -> Iberia à pied : environ 0,85 km, 10 à 11 minutes', () async {
    final it = await ApiFictive().itineraire(grandSocco, iberia, 'pied');
    expect(it, isNotNull);
    expect(it!.distanceM, inInclusiveRange(800, 950));
    expect(it.dureeMin, inInclusiveRange(10, 12));
    expect(it.trace.length, greaterThan(10));
  });

  test('en voiture, le trajet respecte les sens uniques : jamais plus court qu\'à pied', () async {
    final a = ApiFictive();
    final pied = await a.itineraire(grandSocco, iberia, 'pied');
    final voiture = await a.itineraire(grandSocco, iberia, 'voiture');
    expect(voiture, isNotNull);
    expect(voiture!.distanceM, greaterThanOrEqualTo(pied!.distanceM));
  });

  test('stations proches : triées par distance', () async {
    final s = await ApiFictive().stationsProches(grandSocco, n: 5);
    expect(s.length, 5);
    for (var i = 1; i < s.length; i++) {
      expect(s[i].distanceM, greaterThanOrEqualTo(s[i - 1].distanceM!));
    }
  });
}
