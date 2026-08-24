import { useRef, useState } from "react";
import { uploadMeeting, ApiError } from "../api";

const ALLOWED_EXTENSIONS = [".mp3", ".wav", ".m4a"];

interface UploadFormProps {
  onUploaded: (meetingId: string) => void;
}

export function UploadForm({ onUploaded }: UploadFormProps) {
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  function validate(file: File): string | null {
    const ext = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      return `Unsupported file type "${ext}". Allowed: ${ALLOWED_EXTENSIONS.join(", ")}`;
    }
    return null;
  }

  async function handleFile(file: File) {
    const validationError = validate(file);
    if (validationError) {
      setError(validationError);
      return;
    }
    setError(null);
    setIsUploading(true);
    try {
      const { id } = await uploadMeeting(file);
      onUploaded(id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed. Please try again.");
    } finally {
      setIsUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <div
      className="border-2 border-dashed border-slate-300 rounded-xl p-8 text-center bg-white hover:border-slate-400 transition-colors"
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => {
        e.preventDefault();
        const file = e.dataTransfer.files[0];
        if (file) handleFile(file);
      }}
    >
      <p className="text-slate-600 mb-3">Drag an audio file here, or</p>
      <button
        type="button"
        disabled={isUploading}
        className="px-4 py-2 rounded-lg bg-indigo-600 text-white font-medium hover:bg-indigo-700 disabled:opacity-50"
        onClick={() => inputRef.current?.click()}
      >
        {isUploading ? "Uploading..." : "Choose a file"}
      </button>
      <input
        ref={inputRef}
        type="file"
        accept=".mp3,.wav,.m4a"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) handleFile(file);
        }}
      />
      <p className="text-xs text-slate-400 mt-3">Supported formats: .mp3, .wav, .m4a</p>
      {error && <p className="text-sm text-red-600 mt-3">{error}</p>}
    </div>
  );
}
