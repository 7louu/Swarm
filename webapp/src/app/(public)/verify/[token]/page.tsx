interface VerifyPageProps {
  params: Promise<{ token: string }>;
}

export default async function VerifyTokenPage({ params }: VerifyPageProps) {
  const { token } = await params;
  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <div className="space-y-2 text-center">
        <h1 className="text-2xl font-semibold">Verify email</h1>
        <p className="text-sm text-muted-foreground">
          TODO: verify token {token.slice(0, 8)}...
        </p>
      </div>
    </div>
  );
}
