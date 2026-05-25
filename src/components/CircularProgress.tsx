interface CircularProgressProps {
  progress: number    // 0..1, 1 = full ring
  size: number        // px
  strokeWidth: number // px
  accentColor: string
  bgColor: string     // background ring color
  children: React.ReactNode
}

export default function CircularProgress({
  progress, size, strokeWidth, accentColor, bgColor, children,
}: CircularProgressProps) {
  const center = 100
  const radius = 90
  const circumference = 2 * Math.PI * radius

  return (
    <div
      className="relative flex items-center justify-center"
      style={{ width: size, height: size }}
    >
      <svg
        viewBox="0 0 200 200"
        className="w-full h-full"
        style={{ transform: 'rotate(-90deg)' }}
      >
        {/* 背景圆环 */}
        <circle
          cx={center}
          cy={center}
          r={radius}
          fill="none"
          stroke={bgColor}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
        />
        {/* 进度圆环 */}
        <circle
          cx={center}
          cy={center}
          r={radius}
          fill="none"
          stroke={accentColor}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          style={{
            strokeDashoffset: circumference * (1 - progress),
            transition: 'stroke-dashoffset 0.5s cubic-bezier(0.4, 0, 0.2, 1)',
          }}
        />
      </svg>
      {/* 中心文字 */}
      <div className="absolute inset-0 flex items-center justify-center">
        {children}
      </div>
    </div>
  )
}
