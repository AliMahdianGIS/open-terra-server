import { cn } from "cn";

/**
 * The product mark and name. The mark is a 3D tile standing on a stack of two server
 * units: 3D data, hosted. public/favicon.svg is the same drawing.
 */
const Wordmark = ({ className }: { className?: string }) => (
  <div className={cn("flex items-center gap-2", className)}>
    <svg viewBox="0 0 32 32" className="size-9 shrink-0" aria-hidden="true">
      <path d="M6 18.8 16 13 26 18.8 16 24.6Z" fill="#bde9f6" />
      <path d="M6 18.8 16 24.6 16 27.6 6 21.8Z" fill="#0a72d1" />
      <path d="M16 24.6 26 18.8 26 21.8 16 27.6Z" fill="#0b4fa8" />
      <circle cx="9" cy="22.1" r="0.9" fill="#5fd4f0" />
      <path d="M6 14.3 16 8.5 26 14.3 16 20.1Z" fill="#bde9f6" />
      <path d="M6 14.3 16 20.1 16 23.1 6 17.3Z" fill="#0a72d1" />
      <path d="M16 20.1 26 14.3 26 17.3 16 23.1Z" fill="#0b4fa8" />
      <circle cx="9" cy="17.6" r="0.9" fill="#5fd4f0" />
      <path d="M11 14.3 16 17.2 16 10.2 11 7.3Z" fill="#0a72d1" />
      <path d="M16 17.2 21 14.3 21 7.3 16 10.2Z" fill="#0b4fa8" />
      <path d="M16 10.2 21 7.3 16 4.4 11 7.3Z" fill="#5fd4f0" />
    </svg>
    <span className="text-[1.05rem] leading-none font-semibold tracking-[-0.01em]">
      Open Terra Server
    </span>
  </div>
);

export default Wordmark;
