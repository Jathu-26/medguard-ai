"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  FileText,
  UploadCloud,
  Search,
  Eye,
  Trash2,
  RotateCw,
  ExternalLink,
} from "lucide-react";
import { usePatient } from "../../lib/context/patient-context";
import { useAuth } from "../../lib/context/auth-context";
import { useToast } from "../../lib/context/toast-context";
import { apiClient } from "../../lib/api-client";
import { Document } from "../../lib/types";
import { Card } from "../../components/ui/card";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { Badge } from "../../components/ui/badge";
import { Dialog, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from "../../components/ui/dialog";
import {
  formatBytes,
  formatDate,
  confidenceScorePercent,
  confidenceColor,
} from "../../lib/utils";

export default function DocumentsPage() {
  const { activePatient, refreshPatients } = usePatient();
  const { user } = useAuth();
  const isReviewer = user?.role === "clinical_reviewer";
  const { success, error } = useToast();
  const queryClient = useQueryClient();

  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [inspectDoc, setInspectDoc] = useState<Document | null>(null);
  const [deletingDoc, setDeletingDoc] = useState<Document | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(searchQuery.trim()), 250);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  async function downloadDocument(doc: Document) {
    try { await apiClient.downloadDocument(doc.id, doc.original_name); }
    catch { error("Download failed", "Could not download this document."); }
  }

  const { data: documents = [], isLoading } = useQuery({
    queryKey: ["documents", activePatient?.id, debouncedSearch],
    queryFn: () => (activePatient ? apiClient.listDocuments(activePatient.id, debouncedSearch) : []),
    enabled: !!activePatient,
  });

  const { data: inspectPages = [], isLoading: isPagesLoading } = useQuery({
    queryKey: ["document-pages", inspectDoc?.id],
    queryFn: () => (inspectDoc ? apiClient.getDocumentPages(inspectDoc.id) : []),
    enabled: !!inspectDoc,
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => apiClient.deleteDocument(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      queryClient.invalidateQueries({ queryKey: ["overview"] });
      refreshPatients();
      success("Document Deleted", "Document record and extracted items removed.");
      setDeletingDoc(null);
    },
    onError: (err: unknown) => {
      const detail =
        (err as { response?: { data?: { detail?: string } }; message?: string })?.response?.data?.detail ||
        (err as Error)?.message ||
        "Delete failed";
      error("Delete Failed", detail);
    },
  });

  const reprocessMutation = useMutation({
    mutationFn: async (id: string) => {
      const queued = await apiClient.processDocument(id);
      // Poll briefly to see if a running worker completes the job right away
      for (let attempt = 0; attempt < 20; attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 500));
        const job = await apiClient.getProcessingJob(queued.job_id);
        if (job.status === "completed" || job.status === "needs_review" || job.status === "failed") {
          return job;
        }
      }
      return { id: queued.job_id, status: queued.status, error_message: null };
    },
    onSuccess: (job) => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      queryClient.invalidateQueries({ queryKey: ["document-pages"] });
      queryClient.invalidateQueries({ queryKey: ["overview"] });
      queryClient.invalidateQueries({ queryKey: ["alerts"] });
      queryClient.invalidateQueries({ queryKey: ["timeline"] });
      queryClient.invalidateQueries({ queryKey: ["medications"] });
      queryClient.invalidateQueries({ queryKey: ["lab-trends"] });
      if (job.status === "completed") {
        success("Reprocessing Complete", "Document re-analyzed with updated clinical rules.");
      } else if (job.status === "needs_review") {
        error("Needs Manual Review", job.error_message || "Document could not be fully extracted.");
      } else if (job.status === "failed") {
        error("Reprocess Failed", job.error_message || "Document processing failed.");
      } else {
        success("Queued for Worker", "Document processing job queued. Check the Processing Pipeline page for live progress.");
      }
    },
    onError: (err: unknown) => {
      const message = (err as { response?: { data?: { detail?: string } }; message?: string })?.response?.data?.detail || (err as Error)?.message || "Reprocess failed";
      error("Reprocess Failed", message);
    },
  });

  if (!activePatient) {
    return (
      <div className="p-12 text-center rounded-2xl border border-dashed border-slate-200 dark:border-slate-800 space-y-3">
        <FileText className="w-10 h-10 text-slate-400 mx-auto" />
        <h3 className="text-base font-bold text-slate-900 dark:text-slate-100">
          No Active Patient Selected
        </h3>
        <p className="text-xs text-slate-500">
          Select a patient to inspect uploaded PDF medical records and OCR text extractions.
        </p>
        <Link href="/patients">
          <Button size="sm" variant="default">
            Select Patient
          </Button>
        </Link>
      </div>
    );
  }

  const filteredDocs = documents;

  return (
    <div className="max-w-5xl mx-auto space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
            Document & OCR Explorer
          </h2>
          <p className="text-xs md:text-sm text-slate-500 dark:text-slate-400">
            {documents.length} clinical records archived for {activePatient.name}
          </p>
        </div>

        {!isReviewer && (
          <Link href="/upload">
            <Button size="sm" variant="default" className="text-xs gap-1.5 shadow-sm">
              <UploadCloud className="w-3.5 h-3.5" />
              <span>Upload New Document</span>
            </Button>
          </Link>
        )}
      </div>

      {/* Search Input */}
      <div className="max-w-md">
        <Input
          placeholder="Search by file name, classification, or extracted text..."
          icon={<Search className="w-4 h-4" />}
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
      </div>

      {/* Documents Table / Grid */}
      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="h-24 bg-slate-100 dark:bg-slate-800 rounded-2xl animate-pulse" />
          ))}
        </div>
      ) : filteredDocs.length > 0 ? (
        <div className="space-y-3">
          {filteredDocs.map((doc) => {
            const rawConf = doc.overall_confidence ?? doc.ocr_confidence ?? 0;
            const hasConf = rawConf > 0;
            const conf = hasConf ? confidenceScorePercent(rawConf) : null;

            return (
              <Card
                key={doc.id}
                className="p-4 sm:p-5 hover:border-sky-300 dark:hover:border-sky-800 transition-all shadow-sm"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  {/* Left: Icon & Details */}
                  <div className="flex items-start gap-3 min-w-0">
                    <div className="p-3 rounded-xl bg-sky-500/10 text-sky-600 dark:text-sky-400 shrink-0">
                      <FileText className="w-6 h-6" />
                    </div>

                    <div className="min-w-0 space-y-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h4 className="text-sm font-bold text-slate-900 dark:text-slate-100 truncate max-w-sm">
                          {doc.original_name}
                        </h4>
                        <Badge variant="teal" className="text-[10px]">
                          {doc.classification || "Medical Record"}
                        </Badge>
                        {conf !== null ? (
                          <span
                            className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${confidenceColor(
                              rawConf
                            )}`}
                          >
                            {conf}% Confidence
                          </span>
                        ) : (
                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full border border-slate-200 dark:border-slate-700 text-slate-500">
                            Confidence Pending
                          </span>
                        )}
                      </div>

                      <div className="flex items-center gap-3 text-xs text-slate-500">
                        <span>{formatBytes(doc.size_bytes)}</span>
                        <span>•</span>
                        <span>Uploaded {formatDate(doc.created_at)}</span>
                        <span>•</span>
                        <span className="capitalize">{doc.processing_status}</span>
                      </div>
                    </div>
                  </div>

                  {/* Right: Actions */}
                  <div className="flex items-center gap-2 self-end sm:self-center">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setInspectDoc(doc)}
                      className="text-xs gap-1 h-8"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      <span>Inspect OCR</span>
                    </Button>

                    {!isReviewer && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => reprocessMutation.mutate(doc.id)}
                        isLoading={reprocessMutation.isPending && reprocessMutation.variables === doc.id}
                        className="text-xs h-8 p-2"
                        title="Re-run OCR & Rules"
                      >
                        <RotateCw className="w-3.5 h-3.5" />
                      </Button>
                    )}

                    <button
                      type="button"
                      onClick={() => downloadDocument(doc)}
                      className="p-2 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                      title="Download original file"
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                    </button>

                    {!isReviewer && (
                      <button
                        type="button"
                        onClick={() => setDeletingDoc(doc)}
                        className="p-2 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950 transition-colors"
                        title="Delete Document"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      ) : (
        <div className="p-12 text-center rounded-2xl border border-dashed border-slate-200 dark:border-slate-800 space-y-2">
          <FileText className="w-10 h-10 text-slate-400 mx-auto" />
          <p className="text-sm font-semibold text-slate-700 dark:text-slate-300">
            No Documents Found
          </p>
          <p className="text-xs text-slate-500">
            {searchQuery
              ? `No documents match "${searchQuery}".`
              : "Upload medical records to populate the document archive."}
          </p>
        </div>
      )}

      {/* Inspect OCR Extracted Text Dialog */}
      <Dialog
        open={!!inspectDoc}
        onOpenChange={(open) => {
          if (!open) setInspectDoc(null);
        }}
        className="max-w-3xl"
      >
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <FileText className="w-5 h-5 text-sky-600" />
            <span className="truncate">{inspectDoc?.original_name}</span>
          </DialogTitle>
          <DialogDescription>
            OCR Text Extraction & Classification ({inspectDoc?.classification || "Document"})
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4 py-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 border-b border-slate-100 dark:border-slate-800 pb-2">
            <span>Size: {formatBytes(inspectDoc?.size_bytes)}</span>
            <span>Uploaded: {formatDate(inspectDoc?.created_at)}</span>
            <span>Method: {inspectDoc?.text_extraction_method || (inspectDoc?.ocr_used ? "OCR" : "Pending")}</span>
            <span>
              Confidence:{" "}
              {(inspectDoc?.overall_confidence ?? 0) > 0
                ? `${confidenceScorePercent(inspectDoc?.overall_confidence)}%`
                : "Pending"}
            </span>
          </div>

          <div className="space-y-1">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Extracted Document Pages ({inspectPages.length}):
            </span>
            <div className="max-h-80 overflow-y-auto p-4 rounded-xl bg-slate-900 text-slate-200 font-mono text-xs leading-relaxed whitespace-pre-wrap selection:bg-sky-600 space-y-4">
              {isPagesLoading ? (
                <span className="text-slate-400">Loading extracted pages…</span>
              ) : inspectPages.length > 0 ? (
                inspectPages.map((page) => (
                  <div key={page.page_number} className="space-y-1 border-b border-slate-800 pb-3 last:border-b-0 last:pb-0">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-sky-400">
                      Page {page.page_number} · {page.method || "text"} · {confidenceScorePercent(page.confidence)}% conf
                    </div>
                    <div>{page.text || "(Empty page)"}</div>
                  </div>
                ))
              ) : (
                inspectDoc?.extracted_text || "No text could be extracted or document is pending processing."
              )}
            </div>
          </div>
        </div>

        <DialogFooter>
            <Button variant="outline" size="sm" className="gap-1 text-xs" onClick={() => inspectDoc && downloadDocument(inspectDoc)}>
              <ExternalLink className="w-3.5 h-3.5" />
              <span>Download Original File</span>
            </Button>
          <Button variant="default" size="sm" onClick={() => setInspectDoc(null)}>
            Close
          </Button>
        </DialogFooter>
      </Dialog>

      {/* Confirm Delete Dialog */}
      <Dialog
        open={!!deletingDoc}
        onOpenChange={(open) => {
          if (!open) setDeletingDoc(null);
        }}
      >
        <DialogHeader>
          <DialogTitle className="text-rose-600 flex items-center gap-2">
            <Trash2 className="w-5 h-5" />
            <span>Delete Document Record?</span>
          </DialogTitle>
          <DialogDescription>
            Are you sure you want to delete{" "}
            <span className="font-semibold text-slate-900 dark:text-slate-100">
              {deletingDoc?.original_name}
            </span>
            ? This will remove its extracted medications, clinical timeline events, and associated safety warnings.
          </DialogDescription>
        </DialogHeader>

        <DialogFooter>
          <Button variant="outline" onClick={() => setDeletingDoc(null)}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            isLoading={deleteMutation.isPending}
            onClick={() => deletingDoc && deleteMutation.mutate(deletingDoc.id)}
          >
            Delete Document
          </Button>
        </DialogFooter>
      </Dialog>
    </div>
  );
}
