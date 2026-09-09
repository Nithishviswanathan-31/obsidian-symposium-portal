"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { downloadCertificate, myCertificates, type Certificate } from "@/lib/results";

export default function CertificateDetail() {
  const { certificateId } = useParams<{ certificateId: string }>();
  const [certificate, setCertificate] = useState<Certificate | null>(null);
  useEffect(() => { void myCertificates().then((items) => setCertificate(items.find((item) => item.id === certificateId) ?? null)); }, [certificateId]);
  return <main><p className="eyebrow">Certificate</p><h1>{certificate?.event_name ?? certificate?.event_code ?? "Certificate"}</h1><p>Certificate No: {certificate?.certificate_identifier ?? certificateId}</p><a href={downloadCertificate(certificateId)}>Download certificate</a></main>;
}
