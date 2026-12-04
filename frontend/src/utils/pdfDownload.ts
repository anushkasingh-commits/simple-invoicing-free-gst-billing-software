import axios from 'axios';
import { getBlobErrorMessage } from '../api/client';

/** What the button says while the PDF is being made. One ellipsis character; it must fit a 128px phone button. */
export const PDF_BUSY_LABEL = 'Preparing…';
/** The accessible name and tooltip of the busy button. */
export const PDF_BUSY_TITLE = 'Preparing PDF';
export const PDF_DOWNLOAD_FAILED = "Couldn't make the PDF. Check your internet and try again.";
/** How long a PDF request may take. The shared client keeps 10 s for everything else. */
export const PDF_REQUEST_TIMEOUT_MS = 30000;

/** The name the browser saves a file under: it turns `/` into `_` itself, so say that. */
export function pdfFileNameFor(prefix: string, number: string | number): string {
  return `${prefix}_${String(number).replace(/[/\\]/g, '_')}.pdf`;
}

export function pdfDownloadedMessage(fileName: string): string {
  return `${fileName} downloaded. Check your Downloads.`;
}

/**
 * Takes the "a download is running" flag. Returns false when it is already taken, so a
 * second tap does nothing. A ref, set before the first `await`: two taps can arrive before
 * React re-renders a disabled button.
 */
export function beginOnce(flag: { current: boolean }): boolean {
  if (flag.current) return false;
  flag.current = true;
  return true;
}

/**
 * What to tell the person when the PDF could not be made. A request that got no answer
 * (axios says "Network Error" or "timeout of 30000ms exceeded"), a server error (5xx), or an
 * answer with nothing readable in it, gets the plain sentence. A reason the server sent with
 * a 4xx answer is shown as it is.
 */
export async function pdfDownloadErrorMessage(error: unknown): Promise<string> {
  if (axios.isAxiosError(error)) {
    if (!error.response || error.response.status >= 500) return PDF_DOWNLOAD_FAILED;
    return getBlobErrorMessage(error, PDF_DOWNLOAD_FAILED);
  }
  // Thrown by fetchQuotationPdf / fetchDeliveryChallanPdf (see toBlobRequestError).
  if (error instanceof Error && error.message) {
    const { noResponse, status } = error as { noResponse?: boolean; status?: number };
    if (noResponse !== true && !(typeof status === 'number' && status >= 500)) return error.message;
  }
  return PDF_DOWNLOAD_FAILED;
}

/** Clicks a temporary link to `url`, so the browser saves it as `fileName`. */
export function saveFromUrl(url: string, fileName: string): void {
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
}
