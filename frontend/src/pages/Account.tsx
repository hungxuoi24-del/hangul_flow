/** Trang Tài khoản — thông tin cá nhân, đổi mật khẩu, đăng xuất. */
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type MeOut } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Button, Card, ErrorBanner, Input, Label, SuccessBanner } from "../components/ui";

export default function Account() {
  const { user, logout, setUser } = useAuth();
  const navigate = useNavigate();

  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSaved(false);
    if (newPassword.length < 8) {
      setError("Mật khẩu mới phải có ít nhất 8 ký tự.");
      return;
    }
    if (newPassword !== confirm) {
      setError("Hai lần nhập mật khẩu mới không khớp.");
      return;
    }
    setSaving(true);
    try {
      const me = await api.patch<MeOut>("/auth/password", { old_password: oldPassword, new_password: newPassword });
      setUser(me);
      setSaved(true);
      setOldPassword("");
      setNewPassword("");
      setConfirm("");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const doLogout = async () => {
    await logout();
    navigate("/dang-nhap", { replace: true });
  };

  if (!user) return null;

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <div>
        <h1 className="text-xl font-bold text-neutral-900">Tài khoản</h1>
        <p className="mt-0.5 text-sm text-neutral-500">Thông tin cá nhân và bảo mật</p>
      </div>

      <Card className="space-y-2 px-5 py-5">
        <h2 className="font-semibold text-neutral-900">Thông tin</h2>
        <div className="grid gap-1 text-sm">
          <div className="text-neutral-500">
            Tên đăng nhập: <span className="font-medium text-neutral-900">{user.username}</span>
          </div>
          <div className="text-neutral-500">
            Tên hiển thị: <span className="font-medium text-neutral-900">{user.display_name || user.username}</span>
          </div>
          {user.is_admin && (
            <div className="text-neutral-500">
              Vai trò: <span className="font-medium text-primary-700">Quản trị viên</span>
            </div>
          )}
        </div>
      </Card>

      <Card className="space-y-3 px-5 py-5">
        <h2 className="font-semibold text-neutral-900">Đổi mật khẩu</h2>
        {error && <ErrorBanner message={error} />}
        {saved && <SuccessBanner message="Đã đổi mật khẩu thành công. Các thiết bị khác sẽ phải đăng nhập lại." />}
        <form onSubmit={changePassword} className="space-y-3">
          <div>
            <Label htmlFor="pw-old">Mật khẩu hiện tại</Label>
            <Input id="pw-old" type="password" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} autoComplete="current-password" />
          </div>
          <div>
            <Label htmlFor="pw-new">Mật khẩu mới (tối thiểu 8 ký tự)</Label>
            <Input id="pw-new" type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} autoComplete="new-password" />
          </div>
          <div>
            <Label htmlFor="pw-confirm">Nhập lại mật khẩu mới</Label>
            <Input id="pw-confirm" type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" />
          </div>
          <Button type="submit" disabled={saving}>
            {saving ? "Đang lưu..." : "Đổi mật khẩu"}
          </Button>
        </form>
      </Card>

      <Card className="px-5 py-5">
        <Button variant="danger" onClick={() => void doLogout()}>
          Đăng xuất
        </Button>
        <p className="mt-2 text-xs text-neutral-400">Dữ liệu học tập của bạn được lưu an toàn, đăng nhập lại để tiếp tục.</p>
      </Card>
    </div>
  );
}
