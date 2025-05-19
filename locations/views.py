import os
import json
from django.http import JsonResponse
from django.conf import settings
from rest_framework.views import APIView

# Helper to load the JSON file
def load_locations():
    path = os.path.join(settings.BASE_DIR, 'locations', 'ethiopia_addresses.json')  # adjust path as needed
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

class RegionsView(APIView):
    def get(self, request):
        data = load_locations()
        regions = list(data.keys())
        return JsonResponse({'regions': regions})

class ZonesView(APIView):
    def get(self, request):
        region = request.GET.get('region')
        data = load_locations()
        if not region or region not in data:
            return JsonResponse({'zones': []})
        zones = list(data[region].keys())
        return JsonResponse({'zones': zones})

class WoredasView(APIView):
    def get(self, request):
        region = request.GET.get('region')
        zone = request.GET.get('zone')
        data = load_locations()
        if not region or region not in data:
            return JsonResponse({'woredas': []})
        if not zone or zone not in data[region]:
            return JsonResponse({'woredas': []})
        woredas = data[region][zone]
        return JsonResponse({'woredas': woredas})