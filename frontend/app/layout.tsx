import { MotionRoot } from "../components/Motion";
import "@fontsource-variable/inter";
import "./globals.css";
export const metadata = {
  title: "EuroVisa Career Copilot",
  description:
    "Track UK and Netherlands applications and review visa sponsorship.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <MotionRoot>{children}</MotionRoot>
      </body>
    </html>
  );
}
