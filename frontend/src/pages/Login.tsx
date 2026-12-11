/** Trang đăng nhập — đơn giản, không có đăng ký công khai. */
import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Button, Card, ErrorBanner, Input, Label } from "../components/ui";
import { useAuth } from "../lib/auth";

export default function Login() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation() as { state?: { from?: string } };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!username.trim() || !password) {
      setError("Vui lòng nhập tên đăng nhập và mật khẩu.");
      return;
    }
    setLoading(true);
    try {
      await login(username.trim(), password);
      navigate(location.state?.from ?? "/", { replace: true });
    } catch (err) {
      setError((err as Error).message);
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-dvh items-center justify-center bg-neutral-50 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex flex-col items-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary-600 text-2xl font-bold text-white lang-ko">한</div>
          <h1 className="mt-3 text-xl font-bold text-neutral-900">HANGUL FLOW</h1>
          <p className="mt-1 text-sm text-neutral-500">Đăng nhập để tiếp tục học tiếng Hàn</p>
        </div>

        <Card className="px-5 py-5">
          <form onSubmit={submit} className="space-y-4">
            {error && <ErrorBanner message={error} />}
            <div>
              <Label htmlFor="login-username">Tên đăng nhập</Label>
              <Input
                id="login-username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="username"
                autoFocus
                placeholder="Tên tài khoản của bạn"
              />
            </div>
            <div>
              <Label htmlFor="login-password">Mật khẩu</Label>
              <Input
                id="login-password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                placeholder="Mật khẩu"
              />
            </div>
            <Button type="submit" size="lg" className="w-full" disabled={loading}>
              {loading ? "Đang đăng nhập..." : "Đăng nhập"}
            </Button>
          </form>
        </Card>

        <p className="mt-4 text-center text-xs text-neutral-400">
          Tài khoản được quản trị viên cấp. Nếu chưa có, hãy liên hệ người quản lý hệ thống.
        </p>
      </div>
    </div>
  );
}
