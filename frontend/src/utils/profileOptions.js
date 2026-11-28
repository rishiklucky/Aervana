export const LOCATION_PRESETS = [
  { name: 'South Delhi · Hauz Khas', city: 'New Delhi', zone: 'Hauz Khas', country: 'India', lat: 28.5494, lon: 77.2001 },
  { name: 'Gurugram · DLF Phase IV', city: 'Gurugram', zone: 'DLF Phase IV', country: 'India', lat: 28.4646, lon: 77.0819 },
  { name: 'Bengaluru · Indiranagar', city: 'Bengaluru', zone: 'Indiranagar', country: 'India', lat: 12.9784, lon: 77.6408 },
  { name: 'Mumbai · Bandra West', city: 'Mumbai', zone: 'Bandra West', country: 'India', lat: 19.0596, lon: 72.8295 },
];

export const AGE_GROUP_OPTIONS = [
  { value: 'infants_toddlers', label: 'Infants & Toddlers (0–5)' },
  { value: 'children', label: 'Children (6–12)' },
  { value: 'adults', label: 'Adults (13–64)' },
  { value: 'older_adults', label: 'Older Adults (65+)' },
  { value: 'sensitive_respiratory', label: 'Respiratory / Asthma Sensitivity' },
];

export const HOME_TYPE_OPTIONS = [
  { value: 'apartment', label: 'Apartment / Flat' },
  { value: 'independent_house', label: 'Independent House' },
  { value: 'villa_townhouse', label: 'Villa / Townhouse' },
  { value: 'shared_housing', label: 'Shared Housing' },
  { value: 'other', label: 'Other' },
];

export const WORK_STUDY_ROUTINE_OPTIONS = [
  { value: 'office_commute', label: 'Daily Office Commute' },
  { value: 'hybrid', label: 'Hybrid (Office + Home)' },
  { value: 'remote', label: 'Remote / Work from Home' },
  { value: 'school_university', label: 'School / University Routine' },
  { value: 'home_based', label: 'Home-Based / Caregiver' },
];

export const TRANSPORT_OPTIONS = [
  { value: 'petrol_car', label: 'Petrol Car (Single Occupancy)', factor: 0.192 },
  { value: 'diesel_car', label: 'Diesel Car (Single Occupancy)', factor: 0.171 },
  { value: 'carpool', label: 'Carpooling (2+ Occupants)', factor: 0.096 },
  { value: 'electric_vehicle', label: 'Electric Vehicle', factor: 0.065 },
  { value: 'metro_transit', label: 'Public Transport / Metro', factor: 0.035 },
  { value: 'bicycle_walk', label: 'Cycling / Walking', factor: 0.0 },
];

export const COMMUTE_WINDOW_OPTIONS = [
  { value: 'morning_peak', label: 'Morning Peak (7:30–10:30 AM)' },
  { value: 'midday', label: 'Midday (11:00 AM–3:30 PM)' },
  { value: 'evening', label: 'Evening (5:00–8:30 PM)' },
  { value: 'flexible', label: 'Flexible Schedule' },
];

export const OUTDOOR_HABIT_OPTIONS = [
  { value: 'mostly_indoors', label: 'Mostly Indoors' },
  { value: 'morning_walk', label: 'Morning Walk' },
  { value: 'evening_walk', label: 'Evening Walk' },
  { value: 'outdoor_fitness', label: 'Outdoor Running / Cycling' },
  { value: 'children_outdoor_play', label: 'Children Outdoor Play' },
];

export const SUSTAINABILITY_PREF_OPTIONS = [
  { value: 'low_emission_commute', label: 'Low-Emission Commute Alternatives' },
  { value: 'indoor_air_hygiene', label: 'Clean Indoor Air & Filtration' },
  { value: 'energy_conservation', label: 'Home Energy Conservation' },
  { value: 'community_challenges', label: 'Neighborhood Challenges' },
];

export function formatOptionLabel(options, value) {
  return options.find((opt) => opt.value === value)?.label || value;
}

export function buildLocationObject(nameOrPreset) {
  if (typeof nameOrPreset === 'object' && nameOrPreset?.name) {
    return {
      name: nameOrPreset.name,
      city: nameOrPreset.city || nameOrPreset.name,
      zone: nameOrPreset.zone || nameOrPreset.city || nameOrPreset.name,
      country: nameOrPreset.country || 'Global',
      lat: typeof nameOrPreset.lat === 'number' ? nameOrPreset.lat : 28.5494,
      lon: typeof nameOrPreset.lon === 'number' ? nameOrPreset.lon : 77.2001,
    };
  }
  const text = String(nameOrPreset || 'South Delhi · Hauz Khas').trim();
  const preset = LOCATION_PRESETS.find((p) => p.name.toLowerCase() === text.toLowerCase());
  if (preset) return preset;
  const parts = text.split('·').map((s) => s.trim()).filter(Boolean);
  return {
    name: text,
    city: parts[0] || text,
    zone: parts[1] || parts[0] || text,
    country: 'India',
    lat: 28.5494,
    lon: 77.2001,
  };
}
