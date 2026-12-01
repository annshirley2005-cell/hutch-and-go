"""Shipping calculation helpers for Hutch and Go.

Pricing logic:
* Origin & Destination:
    - Domestic (within India)
    - International (e.g. Australia starting from ₹3,000 for initial 250g–500g slab)
* Sender & Destination details:
    - Sender City, Sender Pincode
    - Destination City, Destination Pincode, Destination Country
* Weight:
    - Supports both kg and grams (gm)
* Transport Mode:
    - Air Express, Road Transport, Sea Cargo
"""
import re

# International base tariffs (up to 0.5 kg) and incremental per-kg rates
INTERNATIONAL_DESTINATIONS = {
    'australia': {
        'country': 'Australia',
        'base_air': 3000.0,    # 250 gm / 500 gm parcel starts from ₹3,000
        'base_sea': 2000.0,
        'per_kg_air': 600.0,
        'per_kg_sea': 350.0,
        'eta_air': '3 - 5 days',
        'eta_sea': '15 - 20 days',
    },
    'new zealand': {
        'country': 'New Zealand',
        'base_air': 3000.0,
        'base_sea': 2000.0,
        'per_kg_air': 600.0,
        'per_kg_sea': 350.0,
        'eta_air': '4 - 6 days',
        'eta_sea': '15 - 20 days',
    },
    'united states': {
        'country': 'United States',
        'base_air': 3000.0,
        'base_sea': 2000.0,
        'per_kg_air': 650.0,
        'per_kg_sea': 380.0,
        'eta_air': '3 - 5 days',
        'eta_sea': '20 - 25 days',
    },
    'canada': {
        'country': 'Canada',
        'base_air': 3000.0,
        'base_sea': 2000.0,
        'per_kg_air': 650.0,
        'per_kg_sea': 380.0,
        'eta_air': '4 - 6 days',
        'eta_sea': '20 - 25 days',
    },
    'united kingdom': {
        'country': 'United Kingdom',
        'base_air': 2500.0,
        'base_sea': 1800.0,
        'per_kg_air': 550.0,
        'per_kg_sea': 320.0,
        'eta_air': '3 - 5 days',
        'eta_sea': '18 - 22 days',
    },
    'germany': {
        'country': 'Germany',
        'base_air': 2500.0,
        'base_sea': 1800.0,
        'per_kg_air': 550.0,
        'per_kg_sea': 320.0,
        'eta_air': '3 - 5 days',
        'eta_sea': '18 - 22 days',
    },
    'france': {
        'country': 'France',
        'base_air': 2500.0,
        'base_sea': 1800.0,
        'per_kg_air': 550.0,
        'per_kg_sea': 320.0,
        'eta_air': '3 - 5 days',
        'eta_sea': '18 - 22 days',
    },
    'united arab emirates': {
        'country': 'United Arab Emirates',
        'base_air': 1800.0,
        'base_sea': 1200.0,
        'per_kg_air': 400.0,
        'per_kg_sea': 250.0,
        'eta_air': '2 - 3 days',
        'eta_sea': '8 - 12 days',
    },
    'singapore': {
        'country': 'Singapore',
        'base_air': 2000.0,
        'base_sea': 1400.0,
        'per_kg_air': 450.0,
        'per_kg_sea': 280.0,
        'eta_air': '2 - 4 days',
        'eta_sea': '10 - 14 days',
    },
    'international_default': {
        'country': 'International',
        'base_air': 3000.0,
        'base_sea': 2000.0,
        'per_kg_air': 650.0,
        'per_kg_sea': 380.0,
        'eta_air': '4 - 7 days',
        'eta_sea': '20 - 30 days',
    }
}

COUNTRY_LOOKUP = {
    'australia': 'australia',
    'sydney': 'australia',
    'melbourne': 'australia',
    'brisbane': 'australia',
    'perth': 'australia',
    'nz': 'new zealand',
    'new zealand': 'new zealand',
    'auckland': 'new zealand',
    'us': 'united states',
    'usa': 'united states',
    'united states': 'united states',
    'america': 'united states',
    'new york': 'united states',
    'canada': 'canada',
    'toronto': 'canada',
    'vancouver': 'canada',
    'uk': 'united kingdom',
    'united kingdom': 'united kingdom',
    'london': 'united kingdom',
    'england': 'united kingdom',
    'great britain': 'united kingdom',
    'germany': 'germany',
    'berlin': 'germany',
    'france': 'france',
    'paris': 'france',
    'uae': 'united arab emirates',
    'dubai': 'united arab emirates',
    'abu dhabi': 'united arab emirates',
    'united arab emirates': 'united arab emirates',
    'singapore': 'singapore',
}

DOMESTIC_RATES = {
    'Road': {
        'base': 50.0,       # Initial slab up to 0.5 kg (250g–500g)
        'per_kg': 50.0,     # Per additional kg over 0.5 kg
        'eta': '3 - 5 days',
        'label': '🚚 Road Transport',
    },
    'Air': {
        'base': 100.0,
        'per_kg': 100.0,
        'eta': '1 - 2 days',
        'label': '✈️ Air Express',
    },
    'Sea': {
        'base': 70.0,
        'per_kg': 70.0,
        'eta': '5 - 8 days',
        'label': '🚢 Coastal / Sea Cargo',
    },
}

TRANSPORT_LABELS = {
    'Road': '🚚 Road Transport',
    'Air':  '✈️ Air Express',
    'Sea':  '🚢 Sea Cargo',
}


def resolve_transport_mode(mode_or_service: str) -> str:
    """Normalize mode or service into 'Road', 'Air', or 'Sea'."""
    val = (mode_or_service or '').strip().lower()
    if 'air' in val or 'express' in val:
        return 'Air'
    if 'sea' in val or 'cargo' in val:
        return 'Sea'
    return 'Road'


def parse_weight_to_kg(weight_raw, unit: str = 'kg') -> float:
    """Parse raw weight input (supporting gm and kg) into kilograms."""
    text = str(weight_raw or '').strip().lower()

    # Check for unit inside string (e.g. '250 gm', '250g', '0.25 kg')
    if 'gm' in text or 'g' in text and not text.endswith('kg'):
        num_str = re.sub(r'[^\d.]', '', text)
        try:
            return round(float(num_str) / 1000.0, 3)
        except ValueError:
            return 0.5

    num_str = re.sub(r'[^\d.]', '', text)
    try:
        val = float(num_str)
    except ValueError:
        return 0.5

    if unit and unit.lower() in ('gm', 'g', 'grams'):
        return round(val / 1000.0, 3)

    return round(val, 3)


def detect_international(destination_country: str = '', dropoff: str = '', destination_city: str = '') -> tuple:
    """Detect if the destination is international, and return the matching country key."""
    combined = f"{destination_country} {destination_city} {dropoff}".strip().lower()

    # Explicit India indicator
    if 'india' in combined or 'भारत' in combined:
        # Check if a foreign country was also mentioned as the primary destination
        country_clean = (destination_country or '').strip().lower()
        if country_clean and country_clean != 'india':
            pass
        else:
            return False, None

    for keyword, key in COUNTRY_LOOKUP.items():
        if re.search(rf"\b{re.escape(keyword)}\b", combined):
            return True, key

    # If destination_country is specified and not India, it's international
    c = (destination_country or '').strip().lower()
    if c and c != 'india':
        return True, 'international_default'

    return False, None


def calculate_simple_cost(weight_kg: float, transport_mode: str = 'Road',
                          destination_country: str = 'India', dropoff: str = '') -> float:
    """Calculate the cost based on weight, destination country, and transport mode."""
    quote = quote_shipping(
        destination_country=destination_country,
        dropoff=dropoff,
        weight_raw=weight_kg,
        transport_mode=transport_mode,
    )
    return quote.get('cost', 50.0)


def quote_shipping(sender_city: str = '', sender_pincode: str = '',
                   destination_city: str = '', destination_pincode: str = '',
                   destination_country: str = 'India', pickup: str = '',
                   dropoff: str = '', weight_raw: str = '1',
                   weight_unit: str = 'kg', transport_mode: str = 'Road',
                   service: str = None, **kwargs) -> dict:
    """Build a cost quote based on sender, destination, weight, and transport mode."""
    mode = resolve_transport_mode(transport_mode or service)

    # Parse weight to kilograms
    weight = parse_weight_to_kg(weight_raw, unit=weight_unit)
    if weight <= 0:
        return {"state": "error", "message": "Weight must be greater than 0."}

    # Format human-friendly weight label
    if weight < 1.0:
        weight_display = f"{int(round(weight * 1000))} gm ({weight:.2f} kg)"
    else:
        weight_display = f"{weight:.2f} kg"

    # Detect if destination is International
    is_intl, country_key = detect_international(
        destination_country=destination_country,
        dropoff=dropoff or destination_city,
        destination_city=destination_city,
    )

    breakdown = []
    sender_info = f"{sender_city or 'Origin'}{f' ({sender_pincode})' if sender_pincode else ''}"
    dest_info = f"{destination_city or dropoff or destination_country}{f' ({destination_pincode})' if destination_pincode else ''}"

    if is_intl:
        tariff = INTERNATIONAL_DESTINATIONS.get(country_key, INTERNATIONAL_DESTINATIONS['international_default'])
        dest_country_name = tariff['country']

        # Determine Air vs Sea for international
        if mode == 'Sea':
            base_rate = tariff['base_sea']
            per_kg_rate = tariff['per_kg_sea']
            eta = tariff['eta_sea']
            mode_label = '🚢 Sea Cargo'
        else:
            base_rate = tariff['base_air']
            per_kg_rate = tariff['per_kg_air']
            eta = tariff['eta_air']
            mode_label = '✈️ Air Express'

        # Initial slab covers up to 0.5 kg (e.g. 250 gm parcel to Australia starts from ₹3,000)
        if weight <= 0.5:
            total_cost = base_rate
            breakdown.append(("Route Type", f"International ({dest_country_name})"))
            breakdown.append(("Initial Weight Slab", f"Up to 500 gm / 250 gm @ ₹{base_rate:.0f} base"))
            breakdown.append(("Transport Mode", f"{mode_label} ({eta})"))
            breakdown.append(("Total Courier Charge", f"₹{total_cost:.2f}"))
        else:
            extra_weight = weight - 0.5
            extra_cost = round(extra_weight * per_kg_rate, 2)
            total_cost = round(base_rate + extra_cost, 2)
            breakdown.append(("Route Type", f"International ({dest_country_name})"))
            breakdown.append(("Base Charge (First 0.5 kg)", f"₹{base_rate:.0f}"))
            breakdown.append(("Additional Weight", f"{extra_weight:.2f} kg @ ₹{per_kg_rate:.0f}/kg = ₹{extra_cost:.2f}"))
            breakdown.append(("Transport Mode", f"{mode_label} ({eta})"))
            breakdown.append(("Total Courier Charge", f"₹{total_cost:.2f}"))

        zone_label = f"International · {dest_country_name}"
    else:
        # Domestic (India)
        tariff = DOMESTIC_RATES.get(mode, DOMESTIC_RATES['Road'])
        base_rate = tariff['base']
        per_kg_rate = tariff['per_kg']
        eta = tariff['eta']
        mode_label = tariff['label']
        dest_country_name = 'India'

        if weight <= 0.5:
            total_cost = base_rate
            breakdown.append(("Route Type", "Domestic (India)"))
            breakdown.append(("Initial Weight Slab", f"Up to 500 gm @ ₹{base_rate:.0f} base"))
            breakdown.append(("Transport Mode", f"{mode_label} ({eta})"))
            breakdown.append(("Total Courier Charge", f"₹{total_cost:.2f}"))
        else:
            extra_weight = weight - 0.5
            extra_cost = round(extra_weight * per_kg_rate, 2)
            total_cost = round(base_rate + extra_cost, 2)
            breakdown.append(("Route Type", "Domestic (India)"))
            breakdown.append(("Base Charge (First 0.5 kg)", f"₹{base_rate:.0f}"))
            breakdown.append(("Additional Weight", f"{extra_weight:.2f} kg @ ₹{per_kg_rate:.0f}/kg = ₹{extra_cost:.2f}"))
            breakdown.append(("Transport Mode", f"{mode_label} ({eta})"))
            breakdown.append(("Total Courier Charge", f"₹{total_cost:.2f}"))

        zone_label = "Domestic · India"

    return {
        "state": "success",
        "cost": total_cost,
        "weight": weight,
        "weight_display": weight_display,
        "transport_mode": mode,
        "transport_label": mode_label,
        "destination_country": dest_country_name,
        "sender_info": sender_info,
        "dest_info": dest_info,
        "zone_label": zone_label,
        "eta": eta,
        "breakdown": breakdown,
    }


def quote_for_shipment(shipment=None, pickup=None, dropoff=None, weight_raw=None,
                       transport_mode=None, service=None, sender_city=None,
                       sender_pincode=None, destination_city=None,
                       destination_pincode=None, destination_country=None, **kwargs) -> dict:
    """Quote an existing Shipment row using its stored database fields."""
    if shipment is not None:
        if weight_raw is None:
            weight_raw = getattr(shipment, "weight_kg", 1.0)
        if transport_mode is None:
            transport_mode = getattr(shipment, "transport_mode", None)
        if service is None:
            service = getattr(shipment, "service_type", None)
        if dropoff is None:
            dropoff = getattr(shipment, "destination", "")
        if sender_city is None:
            sender_city = getattr(shipment, "sender_city", "")
        if sender_pincode is None:
            sender_pincode = getattr(shipment, "sender_pincode", "")
        if destination_city is None:
            destination_city = getattr(shipment, "destination_city", "")
        if destination_pincode is None:
            destination_pincode = getattr(shipment, "destination_pincode", "")
        if destination_country is None:
            destination_country = getattr(shipment, "destination_country", "India")

    return quote_shipping(
        sender_city=sender_city or "",
        sender_pincode=sender_pincode or "",
        destination_city=destination_city or "",
        destination_pincode=destination_pincode or "",
        destination_country=destination_country or "India",
        pickup=pickup or "",
        dropoff=dropoff or "",
        weight_raw=weight_raw or 1.0,
        transport_mode=transport_mode,
        service=service,
    )
