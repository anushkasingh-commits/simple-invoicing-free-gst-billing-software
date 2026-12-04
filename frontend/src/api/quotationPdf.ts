import api, { toBlobRequestError } from './client';
import { PDF_REQUEST_TIMEOUT_MS } from '../utils/pdfDownload';
import type { PdfPaper } from '../types/api';

/**
 * The PDF of a quotation or proforma. A failure arrives as a Blob (the request is
 * `responseType: 'blob'`), so it is decoded here and thrown as an Error carrying the
 * server's own message instead of "Request failed with status code 404".
 */
export async function fetchQuotationPdf(quotationId: number, fallback: string, paper?: PdfPaper): Promise<Blob> {
  try {
    const response = await api.get(`/quotations/${quotationId}/pdf`, { params: { paper }, responseType: 'blob', timeout: PDF_REQUEST_TIMEOUT_MS });
    return response.data as Blob;
  } catch (err) {
    throw await toBlobRequestError(err, fallback);
  }
}
