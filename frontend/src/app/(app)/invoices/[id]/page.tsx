import { InvoiceDetail } from '@/components/invoice-detail';

/** The static live demo pre-renders every invoice in its snapshot; the server build stays fully dynamic. */
export async function generateStaticParams() {
  if (process.env.NEXT_PUBLIC_DEMO !== '1') return [];
  const { invoiceIds } = await import('../../../../../public/demo-data/manifest.json');
  return invoiceIds.map((id: number) => ({ id: String(id) }));
}

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <InvoiceDetail id={id} />;
}
