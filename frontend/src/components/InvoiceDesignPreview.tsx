import { useCallback } from 'react';
import { Download, Printer } from 'lucide-react';
import api, { getApiErrorMessage } from '../api/client';
import type { InvoiceDesignChoice } from '../types/api';
import { INVOICE_DESIGN_PREVIEW_PATH, invoiceDesignPreviewParams } from '../utils/invoiceDesign';
import { useEscapeClose } from '../hooks/useEscapeClose';
import PdfPreview, { usePdfPreview } from './PdfPreview';
import PreviewToolbar from './PreviewToolbar';

type InvoiceDesignPreviewProps = {
  /** The unsaved choices on the page behind the modal. */
  choice: InvoiceDesignChoice;
  onClose: () => void;
  onError?: (message: string) => void;
};

/** A sample bill drawn in the chosen design. Nothing is saved; only Print and Download. */
export default function InvoiceDesignPreview({ choice, onClose, onError }: InvoiceDesignPreviewProps) {
  const params = invoiceDesignPreviewParams(choice);

  useEscapeClose(useCallback(() => onClose(), [onClose]));

  const preview = usePdfPreview({
    path: INVOICE_DESIGN_PREVIEW_PATH,
    params,
    errorMessage: 'Unable to load the sample bill preview',
    onError,
  });

  const handleDownload = async () => {
    try {
      const response = await api.get(INVOICE_DESIGN_PREVIEW_PATH, { params, responseType: 'blob' });
      const url = window.URL.createObjectURL(response.data as Blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'sample-bill.pdf';
      link.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      onError?.(getApiErrorMessage(err, 'Unable to download PDF'));
    }
  };

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-labelledby="invoice-design-preview-title">
      <div className="modal-panel modal-panel--invoice-preview">
        <PreviewToolbar
          eyebrow="Invoice design"
          titleId="invoice-design-preview-title"
          title="Sample bill (not saved)"
          primary={{
            label: 'Print',
            icon: <Printer size={16} aria-hidden="true" />,
            onClick: preview.print,
            disabled: !preview.canPrint,
            title: 'Print sample bill',
          }}
          secondary={[
            {
              label: 'Download',
              icon: <Download size={16} aria-hidden="true" />,
              onClick: handleDownload,
              title: 'Download sample bill PDF',
            },
          ]}
          onClose={onClose}
          closeLabel="Close sample bill preview"
        />
        <PdfPreview preview={preview} title="Sample bill PDF preview" />
      </div>
    </div>
  );
}
