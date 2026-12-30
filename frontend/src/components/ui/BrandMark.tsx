interface BrandMarkProps {
  subtitle: string;
  compact?: boolean;
}

export function BrandMark({ subtitle, compact = true }: BrandMarkProps) {
  return (
    <div className="flex items-center gap-2">
      <div
        className={`${
          compact ? 'w-7 h-7 text-label-lg' : 'w-10 h-10 text-headline-md'
        } rounded-sm bg-light-primary text-light-on-primary flex items-center justify-center font-headline font-semibold shrink-0`}
        aria-hidden="true"
      >
        U
      </div>
      <div className="flex flex-col min-w-0">
        <span className="font-headline text-title-md text-light-on-surface leading-tight whitespace-nowrap">
          UserBank
        </span>
        <span className="font-label text-[11px] font-medium text-light-on-surface-variant leading-tight whitespace-nowrap">
          {subtitle}
        </span>
      </div>
    </div>
  );
}
