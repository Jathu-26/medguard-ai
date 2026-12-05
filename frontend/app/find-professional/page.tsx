"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { ExternalLink, MapPin, Phone, Search } from "lucide-react";
import { apiClient } from "../../lib/api-client";
import { ProviderSearchResult, SpecialtyMatch } from "../../lib/types";
import { Button } from "../../components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "../../components/ui/card";
import { Input } from "../../components/ui/input";

function isSafeExternalUrl(url?: string | null): boolean {
  if (!url) return false;
  try {
    const parsed = new URL(url.trim());
    return parsed.protocol === "https:" || parsed.protocol === "http:";
  } catch {
    return false;
  }
}

function FindProfessionalContent() {
  const params = useSearchParams();
  const [location, setLocation] = useState("");
  const [availability, setAvailability] = useState("Any time");
  const [match, setMatch] = useState<SpecialtyMatch | null>(null);
  const [result, setResult] = useState<ProviderSearchResult | null>(null);
  const patientId = params.get("patientId") || undefined;
  const alertId = params.get("alertId") || undefined;
  const category = params.get("category") || undefined;
  const risk = params.get("risk") || undefined;
  const trigger = params.get("trigger") || category || "medical finding";
  const matcher = useMutation({
    mutationFn: () =>
      apiClient.matchSpecialty({
        patient_id: patientId,
        alert_id: alertId,
        alert_type: trigger,
        alert_category: category || trigger,
        lab_category: category,
        risk_level: risk,
      }),
    onSuccess: setMatch,
  });
  const search = useMutation({
    mutationFn: () =>
      apiClient.searchProviders({
        specialty: match?.primary_specialty || "General practitioner",
        fallback_specialty: match?.fallback_specialty,
        location,
        availability_preference: availability,
      }),
    onSuccess: setResult,
  });

  return <div className="max-w-4xl mx-auto space-y-6">
    <div><h1 className="text-xl font-bold">Find Nearby Professional</h1><p className="text-sm text-slate-500">Find real public directory listings for an appropriate healthcare professional.</p></div>
    <Card className="border-amber-200 bg-amber-50 dark:bg-amber-950/20"><CardContent className="p-4 text-xs text-amber-900 dark:text-amber-200">Professional review strongly recommended. This recommendation is based on the type of issue identified in the uploaded records. It is not a diagnosis or formal medical referral. MedGuard AI provides AI-assisted medical document review and does not provide medical diagnosis, treatment, or professional medical advice.</CardContent></Card>
    {!match ? <Card><CardHeader><CardTitle className="text-base">Suggested professional</CardTitle></CardHeader><CardContent><Button onClick={() => matcher.mutate()} disabled={matcher.isPending}>{matcher.isPending ? "Finding specialty…" : "Identify appropriate professional"}</Button>{matcher.isError && <p className="text-sm text-rose-600 mt-3">Unable to identify a specialty. Please try again.</p>}</CardContent></Card> : <>
      <Card><CardHeader><CardTitle className="text-base">{match.primary_specialty} <span className="text-sm font-normal text-slate-500">(fallback: {match.fallback_specialty})</span></CardTitle></CardHeader><CardContent className="space-y-4"><p className="text-sm">{match.explanation}</p><Input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="City or area, e.g. Jaffna" aria-label="City or area" /><select className="w-full rounded-md border p-2 text-sm text-slate-900" value={availability} onChange={(e) => setAvailability(e.target.value)}>{["Today","Tomorrow","This week","Weekdays","Weekends","Morning","Afternoon","Evening","Any time"].map(x => <option key={x}>{x}</option>)}</select><Button onClick={() => search.mutate()} disabled={!location.trim() || search.isPending}><Search className="w-4 h-4 mr-2" />{search.isPending ? "Searching real directory…" : "Search providers"}</Button>{search.isError && <p className="text-sm text-rose-600">{(search.error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || "We could not reach the provider directory right now. Please try again."}</p>}</CardContent></Card>
      {result && <section className="space-y-3"><p className="text-sm text-slate-500">{result.location_label} · searched to {result.radius_used_km} km. {result.availability_note}</p>{result.providers.length === 0 ? <Card><CardContent className="p-5 text-sm">No suitable healthcare providers were found in the selected area. Try widening the search area or choosing a nearby city.</CardContent></Card> : result.providers.map((provider) => <Card key={`${provider.name}-${provider.map_url}`}><CardContent className="p-5 space-y-2"><div className="flex justify-between gap-4"><div><h2 className="font-semibold">{provider.name}</h2><p className="text-xs text-slate-500">{provider.specialty || "N/A"} · {provider.distance_km ?? "N/A"} km</p></div><span className="text-xs text-slate-500">{provider.data_source}</span></div>{provider.address && <p className="text-sm"><MapPin className="inline w-4 h-4" /> {provider.address}</p>}{provider.open_status && <p className="text-xs">{provider.open_status}</p>}<p className="text-xs text-slate-500">{provider.ranking_explanation}</p><div className="flex gap-3 text-sm">{provider.phone && <a href={`tel:${provider.phone}`}><Phone className="inline w-4 h-4" /> Call</a>}{isSafeExternalUrl(provider.map_url) && <a target="_blank" rel="noopener noreferrer" href={provider.map_url}><MapPin className="inline w-4 h-4" /> Map</a>}{isSafeExternalUrl(provider.website) && <a target="_blank" rel="noopener noreferrer" href={provider.website!}><ExternalLink className="inline w-4 h-4" /> Website</a>}</div></CardContent></Card>)}</section>}
    </>}
  </div>;
}

export default function FindProfessionalPage() {
  return <Suspense fallback={<div className="p-8 text-sm text-slate-500">Preparing professional recommendation…</div>}><FindProfessionalContent /></Suspense>;
}
