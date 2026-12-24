import React from 'react';

interface RouteTransitionProps {
  routeKey: string;
  children: React.ReactNode;
}

/**
 * Restrained presentation-only incoming route reveal (~220ms, 6px translation).
 * Providers stay outside so route changes never remount draft/service state.
 */
export const RouteTransition: React.FC<RouteTransitionProps> = ({
  routeKey,
  children,
}) => {
  return (
    <div key={routeKey} className="citizen-route-enter">
      {children}
    </div>
  );
};
