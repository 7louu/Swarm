import { cn } from "@/lib/utils";
import type { ChatViewMessage } from "../types";
import { MessageTimestamp } from "./message-timestamp";

interface UserMessageProps {
  message: ChatViewMessage;
  onRetry?: () => void;
}

export function UserMessage({ message, onRetry }: UserMessageProps) {
  const isFailed = message.status === "failed";
  const isSending = message.status === "sending";

  return (
    <div className="group flex justify-end">
      <div className="flex max-w-[80%] flex-col items-end gap-1">
        <div
          className={cn(
            "rounded-2xl rounded-br-sm bg-primary px-4 py-2.5 text-sm text-primary-foreground shadow-sm",
            isSending && "opacity-70",
            isFailed && "border border-destructive bg-destructive/10 text-foreground"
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
          <MessageTimestamp timestamp={message.timestamp} showOnHover />
        </div>
      </div>
    </div>
  );
}
