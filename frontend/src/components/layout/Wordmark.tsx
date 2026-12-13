import { cn } from "cn";

/**
 * The product mark and name. The mark is a city of three towers rising from the horizon
 * of a globe, the tallest breaking through its rim: the world's cities, published in 3D.
 * public/favicon.svg is the same drawing.
 */
const Wordmark = ({ className }: { className?: string }) => (
  <div className={cn("flex items-center gap-2", className)}>
    <svg viewBox="0 0 32 32" className="size-9 shrink-0" aria-hidden="true">
      <circle cx="16" cy="16.5" r="12.6" fill="#e6f7fc" />
      <path d="M5.11 19.5H26.89A11.3 11.3 0 0 1 5.11 19.5Z" fill="#bde9f6" />
      <path d="M7.7 20.44 10.4 22 10.4 15.5 7.7 13.94Z" fill="#0a72d1" />
      <path d="M10.4 22 13.1 20.44 13.1 13.94 10.4 15.5Z" fill="#0b4fa8" />
      <path d="M10.4 15.5 13.1 13.94 10.4 12.38 7.7 13.94Z" fill="#5fd4f0" />
      <path d="M18.9 20.44 21.6 22 21.6 12.5 18.9 10.94Z" fill="#0a72d1" />
      <path d="M21.6 22 24.3 20.44 24.3 10.94 21.6 12.5Z" fill="#0b4fa8" />
      <path d="M21.6 12.5 24.3 10.94 21.6 9.38 18.9 10.94Z" fill="#5fd4f0" />
      <circle cx="16" cy="16.5" r="12.6" fill="none" stroke="#0a72d1" strokeWidth="2.2" />
      <path d="M12.6 22.04 16 24 16 5.5 12.6 3.54Z" fill="#0a72d1" />
      <path d="M16 24 19.4 22.04 19.4 3.54 16 5.5Z" fill="#0b4fa8" />
      <path d="M16 5.5 19.4 3.54 16 1.57 12.6 3.54Z" fill="#5fd4f0" />
    </svg>
    <span className="text-[1.05rem] leading-none font-semibold tracking-[-0.01em]">
      Open Terra
    </span>
  </div>
);

export default Wordmark;
