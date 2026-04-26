import React from "react";

interface SkeletonProps {
  width?: number | string;
  height?: number | string;
  radius?: number;
  style?: React.CSSProperties;
}

export const Skeleton: React.FC<SkeletonProps> = ({
  width = "100%",
  height = 16,
  radius = 6,
  style,
}) => (
  <div
    className="skeleton"
    style={{ width, height, borderRadius: radius, ...style }}
  />
);

interface SkeletonListProps {
  rows?: number;
  height?: number;
  gap?: number;
}

export const SkeletonList: React.FC<SkeletonListProps> = ({
  rows = 5,
  height = 56,
  gap = 10,
}) => (
  <div style={{ display: "grid", gap }}>
    {Array.from({ length: rows }).map((_, i) => (
      <Skeleton key={i} height={height} />
    ))}
  </div>
);
