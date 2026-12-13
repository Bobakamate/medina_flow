import 'package:geolocator/geolocator.dart';
import 'package:latlong2/latlong.dart';

/// La position de l'usager. [reelle] est faux quand on utilise la position de démonstration.
class PositionUsager {
  final LatLng point;
  final bool reelle;
  const PositionUsager(this.point, this.reelle);
}

/// Position de démonstration : le Grand Socco.
const grandSocco = LatLng(35.7843, -5.8131);

bool _dansLaZone(LatLng p) => p.latitude > 35.70 && p.latitude < 35.83 && p.longitude > -5.95 && p.longitude < -5.76;

/// Demande la position GPS. Si l'usager refuse, si le GPS ne répond pas
/// ou s'il est hors de Tanger-Médina, on prend le Grand Socco.
Future<PositionUsager> positionActuelle() async {
  try {
    if (!await Geolocator.isLocationServiceEnabled()) return const PositionUsager(grandSocco, false);
    var permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) permission = await Geolocator.requestPermission();
    if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) {
      return const PositionUsager(grandSocco, false);
    }
    final p = await Geolocator.getCurrentPosition(
      locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, timeLimit: Duration(seconds: 8)),
    );
    final point = LatLng(p.latitude, p.longitude);
    return _dansLaZone(point) ? PositionUsager(point, true) : const PositionUsager(grandSocco, false);
  } catch (_) {
    return const PositionUsager(grandSocco, false);
  }
}
