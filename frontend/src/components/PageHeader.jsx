export default function PageHeader({ title, subtitle, action }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
      <div>
        <h1 className="text-lg font-semibold text-base-100 tracking-tight">{title}</h1>
        {subtitle && <p className="text-xs text-base-500 mt-1">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}