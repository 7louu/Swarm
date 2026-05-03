import { Pencil } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ChatViewMessage } from "../types";
import { MessageTimestamp } from "./message-timestamp";

interface UserMessageProps {
  message: ChatViewMessage;
  onRetry?: () => void;
  onEdit?: (content: string) => void;
}

export function UserMessage({ message, onRetry, onEdit }: UserMessageProps) {
  const isFailed = message.status === "failed";
  const isCancelled = message.status === "cancelled";
  const isSending = message.status === "sending";
  const showRetry = isFailed || isCancelled;

  return (
    <div className="group flex justify-end">
      <div className="flex max-w-[80%] flex-col items-end gap-1">
        <div
          className={cn(
            "rounded-2xl rounded-br-sm bg-primary px-4 py-2.5 text-sm text-primary-foreground shadow-sm",
            isSending && "opacity-70",
            isFailed && "border border-destructive bg-destructive/10 text-foreground",
            isCancelled && "border border-border bg-muted text-foreground"
          )}
        >
          <p className="whitespace-pre-wrap break-words">{message.content}</p>
        </div>
        <div className="flex items-center gap-2 px-1">
          {isSending && (
            <span className="text-xs text-muted-foreground">Sending...</span>
          )}
          {isFailed && (
            <span className="text-xs text-destructive">
              Failed to send request.{" "}
              {onRetry ? (
                <button
                  type="button"
                  onClick={onRetry}
                  className="font-medium underline-offset-2 hover:underline"
                >
                  Try again.
                </button>
              ) : (
                "Try again."
              )}
            </span>
          )}
          {isCancelled && (
            <span className="text-xs text-muted-foreground">
              Stopped.{" "}
              {onRetry ? (
                <button
                  type="button"
                  onClick={onRetry}
                  className="font-medium text-foreground underline-offset-2 hover:underline"
                >
                  Resume.
                </button>
              ) : null}
            </span>
          )}
          {onEdit && !showRetry && !isSending ? (
            <button
              type="button"
              aria-label="Edit message"
              onClick={() => onEdit(message.content)}
              className={cn(
                "inline-flex h-6 w-6 items-center justify-center rounded-md text-muted-foreground/60",
                "opacity-0 transition-opacity group-hover:opacity-100",
                "hover:text-foreground focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              )}
            >
              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          ) : null}
          <MessageTimestamp timestamp={message.timestamp} showOnHover />
        </div>
      </div>
    </div>
  );
}
