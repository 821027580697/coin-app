export function LoadingSpinner({ size = "md" }: { size?: "sm" | "md" | "lg" }) {
  const dims = { sm: "h-4 w-4", md: "h-8 w-8", lg: "h-12 w-12" };
  return (
    <div className="flex items-center justify-center p-4">
      <div className={`animate-spin rounded-full border-b-2 border-primary-400 ${dims[size]}`} />
    </div>
  );
}

export function PageLoader() {
  return (
    <div className="flex items-center justify-center min-h-[400px]">
      <div className="text-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-400 mx-auto" />
        <p className="text-gray-500 mt-4 text-sm">데이터를 불러오는 중...</p>
      </div>
    </div>
  );
}

export function ErrorState({
  message = "데이터를 불러올 수 없습니다",
  onRetry,
}: {
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex items-center justify-center min-h-[200px]">
      <div className="text-center">
        <p className="text-red-400 mb-2">{message}</p>
        {onRetry && (
          <button onClick={onRetry} className="btn-secondary text-sm">
            다시 시도
          </button>
        )}
      </div>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
}: {
  icon?: React.ReactNode;
  title: string;
  description?: string;
}) {
  return (
    <div className="text-center py-12">
      {icon && <div className="mx-auto text-gray-600 mb-4">{icon}</div>}
      <p className="text-gray-400">{title}</p>
      {description && <p className="text-gray-500 text-sm mt-1">{description}</p>}
    </div>
  );
}
