// 深圳常用版本提示，不作为学校当年选用目录。没有依据的科目让老师自己选。
export const shenzhen = "广东深圳";
export const custom = "其他（手动填写）";
const shared: Record<string, string> = {
  语文: "统编版",
  数学: "北师大版",
  道德与法治: "统编版",
};
const primary: Record<string, string> = {
  ...shared,
  英语: "沪教牛津版（深圳小学英语）",
};
const junior: Record<string, string> = {
  ...shared,
  英语: "沪教牛津版（深圳初中英语）",
  历史: "统编版",
  地理: "人教版",
  生物: "人教版",
  物理: "人教版",
  化学: "人教版",
};
export function recommendation(grade: string, subject: string) {
  return (
    (["七年级", "八年级", "九年级"].includes(grade) ? junior : primary)[
      subject
    ] ?? ""
  );
}
const alternatives = [
  "人教版",
  "北师大版",
  "统编版",
  "苏教版",
  "外研版",
  "沪教版",
  "教科版",
  "浙教版",
  "冀教版",
  "粤教版",
  "粤教粤科版",
  "粤人版",
  "湘教版",
  "沪科版",
  "沪粤版",
  "通用",
];
export function editions(grade: string, subject: string) {
  const main = recommendation(grade, subject);
  const extra =
    subject === "英语"
      ? ["沪教牛津版", "人教版（PEP）", "人教版（新目标）", "译林版"]
      : [];
  return [
    ...new Set([main, ...extra, ...alternatives, custom].filter(Boolean)),
  ];
}
