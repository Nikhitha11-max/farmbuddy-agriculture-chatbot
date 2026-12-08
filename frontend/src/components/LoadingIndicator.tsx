export function LoadingIndicator() {
  return (
    <div role="status" className="loading">
      <span className="loading-dots" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
      FarmBuddy is thinking...
    </div>
  );
}
