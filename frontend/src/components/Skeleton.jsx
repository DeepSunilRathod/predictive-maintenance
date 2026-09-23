export function Skeleton({ className = "" }) {
  return <div className={`animate-pulse bg-base-800 rounded ${className}`} />;
}

export function SkeletonCard() {
  return (
    <div className="bg-base-900 border border-base-700 rounded-sm p-4 flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <Skeleton className="h-4 w-24" />
        <Skeleton className="h-5 w-16 rounded-full" />
      </div>
      <Skeleton className="h-8 w-32" />
      <Skeleton className="h-3 w-full" />
    </div>
  );
}

export function SkeletonLine({ className = "h-4 w-full" }) {
  return <Skeleton className={className} />;
}