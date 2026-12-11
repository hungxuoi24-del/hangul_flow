/** Trang Cài đặt — mục tiêu học, âm thanh, hiển thị, quản lý dữ liệu. */
import { useCallback, useEffect, useState } from "react";
import { api, type AppSettings } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Button, Card, ErrorBanner, Input, Label, Select, Spinner, SuccessBanner } from "../components/ui";
import AdminUsers from "../components/AdminUsers";
import { speechSupported } from "../lib/utils";

export default function Settings() {
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetDone, setResetDone] = useState(false);
  const { user } = useAuth();

  const load = useCallback(() => {
    setLoading(true);
    api
      .get<AppSettings>("/settings")
      .then(setSettings)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(load, [load]);

  const save = async (patch: Partial<AppSettings>) => {
    setError(null);
    setSaved(false);
    try {
      const next = await api.patch<AppSettings>("/settings", patch);
      setSettings(next);
      setSaved(true);
      setTimeout(() => setSaved(false), 2500);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const resetData = async () => {
    if (!window.confirm("Xóa TOÀN BỘ dữ liệu học tập (bài học, từ vựng, ngữ pháp, tiến độ)? Hành động này không thể hoàn tác.")) return;
    setResetting(true);
    try {
      await api.delete("/settings/data");
      setResetDone(true);
      setTimeout(() => setResetDone(false), 4000);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setResetting(false);
    }
  };

  if (loading) return <Spinner />;
  if (!settings) return null;

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <div>
        <h1 className="text-xl font-bold text-neutral-900">Cài đặt</h1>
        <p className="mt-0.5 text-sm text-neutral-500">Điều chỉnh mục tiêu và trải nghiệm học của bạn</p>
      </div>

      {error && <ErrorBanner message={error} />}
      {saved && <SuccessBanner message="Đã lưu cài đặt." />}
      {resetDone && <SuccessBanner message="Đã xóa toàn bộ dữ liệu học tập." />}

      {user?.is_admin && <AdminUsers />}

      <Card className="space-y-4 px-5 py-5">
        <h2 className="font-semibold text-neutral-900">Mục tiêu học tập</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <Label htmlFor="s-goal">Thời gian học mỗi ngày (phút)</Label>
            <Input
              id="s-goal"
              type="number"
              min={5}
              max={300}
              value={settings.daily_goal_minutes}
              onChange={(e) => {
                const v = Number(e.target.value);
                if (v >= 5 && v <= 300) setSettings({ ...settings, daily_goal_minutes: v });
              }}
              onBlur={() => void save({ daily_goal_minutes: settings.daily_goal_minutes })}
            />
            <p className="mt-1 text-xs text-neutral-400">Hệ thống điều chỉnh khối lượng nhiệm vụ theo mục tiêu này</p>
          </div>
          <div>
            <Label htmlFor="s-diff">Mức độ khó</Label>
            <Select
              id="s-diff"
              value={settings.difficulty}
              onChange={(e) => {
                setSettings({ ...settings, difficulty: e.target.value });
                void save({ difficulty: e.target.value });
              }}
            >
              <option value="dễ">Dễ — cho người mới bắt đầu</option>
              <option value="trung bình">Trung bình — phù hợp TOPIK I</option>
              <option value="khó">Khó — hướng đến TOPIK 2</option>
            </Select>
          </div>
        </div>
      </Card>

      <Card className="space-y-4 px-5 py-5">
        <h2 className="font-semibold text-neutral-900">Âm thanh và hiển thị</h2>
        <label className="flex items-center justify-between gap-3">
          <span>
            <span className="block text-sm font-medium text-neutral-800">Phát âm bằng giọng đọc</span>
            <span className="block text-xs text-neutral-400">
              {speechSupported() ? "Trình duyệt của bạn hỗ trợ đọc tiếng Hàn" : "Trình duyệt này không hỗ trợ — tính năng nghe sẽ bị ẩn"}
            </span>
          </span>
          <input
            type="checkbox"
            className="h-5 w-5 accent-primary-600"
            checked={settings.sound_enabled}
            disabled={!speechSupported()}
            onChange={(e) => {
              setSettings({ ...settings, sound_enabled: e.target.checked });
              void save({ sound_enabled: e.target.checked });
            }}
          />
        </label>
        <label className="flex items-center justify-between gap-3">
          <span>
            <span className="block text-sm font-medium text-neutral-800">Hiển thị cách đọc (phiên âm)</span>
            <span className="block text-xs text-neutral-400">Hiện phần cách đọc dưới mỗi từ tiếng Hàn</span>
          </span>
          <input
            type="checkbox"
            className="h-5 w-5 accent-primary-600"
            checked={settings.show_romaja}
            onChange={(e) => {
              setSettings({ ...settings, show_romaja: e.target.checked });
              void save({ show_romaja: e.target.checked });
            }}
          />
        </label>
      </Card>

      <Card className="space-y-3 px-5 py-5">
        <h2 className="font-semibold text-neutral-900">Tích hợp AI</h2>
        <p className="text-sm text-neutral-600">
          Các chức năng AI (nhận diện ảnh bài học, tạo quiz, kế hoạch hằng ngày, giải thích câu sai)
          dùng Google Gemini. Khóa API được lưu an toàn ở máy chủ, không bao giờ gửi xuống trình duyệt.
          Khi chưa cấu hình khóa, hệ thống dùng phương án dự phòng không AI và bạn vẫn dùng được toàn bộ chức năng học.
        </p>
        <p className="text-xs text-neutral-400">
          Ảnh tải lên chỉ được dùng để nhận diện nội dung bài học và không được lưu lại trên dịch vụ bên ngoài.
        </p>
      </Card>

      <Card className="space-y-3 border-red-100 px-5 py-5">
        <h2 className="font-semibold text-neutral-900">Dữ liệu học tập</h2>
        <p className="text-sm text-neutral-600">
          Xóa toàn bộ bài học, từ vựng, ngữ pháp, nhiệm vụ và tiến độ. Cài đặt sẽ được giữ nguyên.
        </p>
        <Button variant="danger" onClick={() => void resetData()} disabled={resetting}>
          {resetting ? "Đang xóa..." : "Xóa toàn bộ dữ liệu học tập"}
        </Button>
      </Card>
    </div>
  );
}
