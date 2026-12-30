import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { Crosshair, Loader2, MapPin } from 'lucide-react'

// Fix default Leaflet marker icons under Vite bundling
const pinIcon = L.divIcon({
  className: 'custom-grievance-pin',
  html: `<div style="width:28px;height:28px;border-radius:50% 50% 50% 0;background:#DC2626;transform:rotate(-45deg);border:3px solid #fff;box-shadow:0 3px 10px rgba(0,0,0,0.35);display:flex;align-items:center;justify-content:center;"><div style="width:8px;height:8px;border-radius:50%;background:#fff;transform:rotate(45deg);"></div></div>`,
  iconSize: [28, 28],
  iconAnchor: [14, 28],
})

const DEFAULT_LAT = 19.1383 // Nanded district center
const DEFAULT_LNG = 77.3210

interface LocationPickerMapProps {
  latitude: number | null
  longitude: number | null
  onChange?: (coords: { lat: number; lng: number; addressLabel?: string }) => void
  readOnly?: boolean
  heightClass?: string
}

export function LocationPickerMap({
  latitude,
  longitude,
  onChange,
  readOnly = false,
  heightClass = 'h-64',
}: LocationPickerMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<L.Map | null>(null)
  const markerRef = useRef<L.Marker | null>(null)
  const [locating, setLocating] = useState(false)
  const [address, setAddress] = useState('')
  const [geoError, setGeoError] = useState('')

  const reverseGeocode = async (lat: number, lng: number) => {
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${lat}&lon=${lng}`,
        { headers: { Accept: 'application/json' } }
      )
      if (!res.ok) return ''
      const data = await res.json()
      const label = (data.display_name as string) || ''
      setAddress(label)
      return label
    } catch {
      return ''
    }
  }

  const placePin = async (lat: number, lng: number, pan = true) => {
    const map = mapRef.current
    if (!map) return
    if (markerRef.current) {
      markerRef.current.setLatLng([lat, lng])
    } else {
      const marker = L.marker([lat, lng], { icon: pinIcon, draggable: !readOnly }).addTo(map)
      if (!readOnly) {
        marker.on('dragend', async () => {
          const pos = marker.getLatLng()
          const lbl = await reverseGeocode(pos.lat, pos.lng)
          onChange?.({ lat: Number(pos.lat.toFixed(6)), lng: Number(pos.lng.toFixed(6)), addressLabel: lbl })
        })
      }
      markerRef.current = marker
    }
    if (pan) {
      map.setView([lat, lng], Math.max(map.getZoom(), 15))
    }
    const lbl = await reverseGeocode(lat, lng)
    if (!readOnly) {
      onChange?.({ lat: Number(lat.toFixed(6)), lng: Number(lng.toFixed(6)), addressLabel: lbl })
    }
  }

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return
    const initLat = latitude ?? DEFAULT_LAT
    const initLng = longitude ?? DEFAULT_LNG
    const map = L.map(containerRef.current).setView([initLat, initLng], latitude ? 16 : 12)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map)
    mapRef.current = map

    if (latitude !== null && longitude !== null) {
      const marker = L.marker([latitude, longitude], { icon: pinIcon, draggable: !readOnly }).addTo(map)
      if (!readOnly) {
        marker.on('dragend', async () => {
          const pos = marker.getLatLng()
          const lbl = await reverseGeocode(pos.lat, pos.lng)
          onChange?.({ lat: Number(pos.lat.toFixed(6)), lng: Number(pos.lng.toFixed(6)), addressLabel: lbl })
        })
      }
      markerRef.current = marker
      reverseGeocode(latitude, longitude)
    }

    if (!readOnly) {
      map.on('click', (e: L.LeafletMouseEvent) => {
        placePin(e.latlng.lat, e.latlng.lng, false)
      })
      // Automatically request real-time device GPS location on mount
      if (latitude === null && longitude === null && navigator.geolocation) {
        setLocating(true)
        navigator.geolocation.getCurrentPosition(
          async (pos) => {
            await placePin(pos.coords.latitude, pos.coords.longitude, true)
            setLocating(false)
          },
          () => {
            setGeoError('Allow browser Location permission for real-time GPS, or click/drag the pin anywhere on the map.')
            setLocating(false)
          },
          { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
        )
      }
    }

    return () => {
      map.remove()
      mapRef.current = null
      markerRef.current = null
    }
  }, [])

  const handleUseMyGps = () => {
    setGeoError('')
    if (!navigator.geolocation) {
      setGeoError('GPS not supported in this browser. Click anywhere on the map to pin the location.')
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        await placePin(pos.coords.latitude, pos.coords.longitude, true)
        setLocating(false)
      },
      () => {
        setGeoError('Location permission denied or unavailable. Click anywhere on the map to pin & point manually!')
        setLocating(false)
      },
      { enableHighAccuracy: true, timeout: 8000 }
    )
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#12345A]">
          <MapPin className="w-4 h-4 text-rose-600" />
          {readOnly ? 'Pinned Exact Grievance Location' : 'Exact Location Map (Click or Drag Pin)'}
        </div>
        {!readOnly && (
          <button
            type="button"
            onClick={handleUseMyGps}
            disabled={locating}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#12345A] px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-[#1E4976] disabled:opacity-60 cursor-pointer"
          >
            {locating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Crosshair className="w-3.5 h-3.5" />}
            Use My Current GPS
          </button>
        )}
      </div>

      <div ref={containerRef} className={`w-full ${heightClass} rounded-xl border border-slate-300 overflow-hidden z-0`} />

      {geoError && <p className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5">{geoError}</p>}

      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#52607A]">
        <span className="font-mono">
          {latitude !== null && longitude !== null
            ? `Pin: ${latitude.toFixed(6)}, ${longitude.toFixed(6)}`
            : readOnly
              ? 'No GPS pin attached.'
              : 'Not at the problem spot? Just click anywhere on the map or drag the red pin!'}
        </span>
        {address && <span className="truncate max-w-md" title={address}>📍 {address}</span>}
      </div>
    </div>
  )
}
