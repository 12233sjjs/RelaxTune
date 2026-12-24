#pragma once
#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <CoreFoundation/CoreFoundation.h>

@interface CAAnimation : NSObject
@property(nonatomic) CFTimeInterval duration;
@property(nonatomic) float repeatCount;
@property(nonatomic) NSUInteger durationWrites;
@property(nonatomic) BOOL throwOnNextDuration;
@property(nonatomic, copy) void (^duringDuration)(void);
@end
@interface CAPropertyAnimation : CAAnimation
@property(nonatomic, copy) NSString *keyPath;
@end
@interface CABasicAnimation : CAPropertyAnimation @end
@interface CASpringAnimation : CABasicAnimation
@property(nonatomic) CGFloat damping;
@property(nonatomic) CGFloat stiffness;
@property(nonatomic) CGFloat velocity;
@property(nonatomic) CGFloat initialVelocity;
@property(nonatomic, readonly) CFTimeInterval settlingDuration;
@property(nonatomic) NSUInteger springDurationWrites;
@property(nonatomic) NSUInteger dampingWrites;
@property(nonatomic) NSUInteger stiffnessWrites;
@property(nonatomic) NSUInteger velocityWrites;
@end
@interface CALayer : NSObject
@property(nonatomic) NSUInteger addCalls;
@property(nonatomic, strong) CAAnimation *lastAnimation;
@property(nonatomic, copy) NSString *lastKey;
- (void)addAnimation:(CAAnimation *)animation forKey:(NSString *)key;
@end
