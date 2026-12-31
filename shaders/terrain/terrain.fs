#version 330

in vec3 worldPos;
in vec3 worldNormal;
in vec4 vColor;
in vec2 vTexCoord;

uniform vec3 sunDir;
uniform vec3 sunColor;
uniform vec3 ambientColor;
uniform vec3 fogColor;
uniform float fogDensity;
uniform vec3 camPos;
uniform float elevMin;
uniform float elevScale;
uniform float renderModeF;
uniform float timeVal;
uniform float enableSnow;
uniform float enableFog;
uniform float enableTonemap;

out vec4 finalColor;

float hash21(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

float valueNoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

void main() {
    vec3 N = normalize(worldNormal);
    float elev = elevMin + worldPos.y * elevScale;
    float slope = N.y;
    float dist = length(worldPos - camPos);
    int renderMode = int(renderModeF + 0.5);

    if (renderMode == 7) {
        finalColor = vec4(vec3(0.5), 1.0);
        return;
    }
    if (renderMode == 8) {
        float NdL = max(dot(N, sunDir), 0.0);
        finalColor = vec4(vec3(0.15 + NdL * 0.75), 1.0);
        return;
    }
    if (renderMode == 9) {
        float t = clamp((elev - 500.0) / 7500.0, 0.0, 1.0);
        vec3 lo = vec3(0.0, 0.3, 0.0);
        vec3 mid = vec3(0.6, 0.4, 0.1);
        vec3 hi = vec3(1.0, 1.0, 1.0);
        vec3 col = t < 0.5 ? mix(lo, mid, t * 2.0) : mix(mid, hi, (t - 0.5) * 2.0);
        finalColor = vec4(col, 1.0);
        return;
    }

    float n1 = valueNoise(worldPos.xz * 0.015);
    float n2 = valueNoise(worldPos.xz * 0.04 + 73.0);

    float forestT = smoothstep(2000.0, 3000.0, elev);
    float alpineT = smoothstep(3000.0, 3800.0, elev);
    float rockT = smoothstep(3500.0, 4500.0, elev);

    vec3 forest = mix(vec3(0.07, 0.13, 0.04), vec3(0.14, 0.22, 0.07), n1);
    vec3 alpine = mix(vec3(0.19, 0.17, 0.10), vec3(0.16, 0.20, 0.09), n2);
    vec3 darkRock = vec3(0.22, 0.19, 0.15);
    vec3 granite = vec3(0.42, 0.39, 0.34);
    vec3 cliff = vec3(0.33, 0.28, 0.22);
    vec3 rock = mix(darkRock, granite, n1);
    rock = mix(rock, cliff, n2 * 0.3);
    rock = mix(rock, vec3(0.44, 0.41, 0.37), smoothstep(4500.0, 6500.0, elev) * 0.3);
    vec3 gravel = mix(vec3(0.28, 0.24, 0.18), vec3(0.33, 0.29, 0.22), n2);

    vec3 baseColor = mix(forest, alpine, forestT);
    baseColor = mix(baseColor, mix(gravel, rock, 0.55), alpineT);
    baseColor = mix(baseColor, rock, rockT);

    float slopeRock = smoothstep(0.55, 0.25, slope);
    baseColor = mix(baseColor, rock, slopeRock * 0.85);

    float snowCoverage = 0.0;
    vec3 snowColor = vec3(0.92, 0.93, 0.95);

    if (elev > 3000.0) {
        float elevFactor = smoothstep(3500.0, 5500.0, elev);
        float slopeFactor = smoothstep(0.15, 0.7, slope);
        float highElev = smoothstep(5500.0, 7000.0, elev);
        slopeFactor = mix(slopeFactor, max(slopeFactor, 0.4), highElev);

        float patchZone = 1.0 - smoothstep(3500.0, 4500.0, elev);
        float patch = smoothstep(0.3, 0.7, n2);
        elevFactor *= mix(1.0, patch, patchZone * 0.6);

        snowCoverage = elevFactor * slopeFactor;
        snowCoverage += (n1 - 0.5) * 0.08 * elevFactor;
        snowCoverage *= smoothstep(0.1, 0.25, slope);
        snowCoverage = clamp(snowCoverage, 0.0, 1.0);

        if (snowCoverage > 0.05) {
            float NdotL = max(dot(N, sunDir), 0.0);
            vec3 sunlit = vec3(0.95, 0.94, 0.93);
            vec3 shadow = vec3(0.63, 0.70, 0.80);
            snowColor = mix(shadow, sunlit, smoothstep(-0.05, 0.5, NdotL));
            snowColor = mix(snowColor, snowColor * vec3(0.82, 0.90, 0.98),
                smoothstep(5800.0, 7200.0, elev) * 0.2);
        }
    }

    float snowActive = snowCoverage * step(0.5, enableSnow);
    vec3 albedo = mix(baseColor, snowColor, snowActive);

    if (renderMode == 1) { finalColor = vec4(sqrt(albedo), 1.0); return; }
    if (renderMode == 2) { finalColor = vec4(N * 0.5 + 0.5, 1.0); return; }
    if (renderMode == 3) { finalColor = vec4(vec3(snowActive), 1.0); return; }
    if (renderMode == 4) {
        vec3 mv = vec3(0.1, 0.6, 0.1) * max(1.0 - forestT, 0.0)
                 + vec3(0.6, 0.6, 0.1) * max(forestT - alpineT, 0.0)
                 + vec3(0.5, 0.3, 0.1) * max(alpineT - rockT, 0.0)
                 + vec3(0.5) * rockT * (1.0 - snowCoverage)
                 + vec3(1.0) * snowCoverage;
        finalColor = vec4(mv, 1.0); return;
    }
    if (renderMode == 5) { finalColor = vec4(vec3(max(dot(N, sunDir), 0.0)), 1.0); return; }
    if (renderMode == 6) { finalColor = vec4(vec3(clamp(1.0 - exp(-fogDensity * dist), 0.0, 1.0)), 1.0); return; }

    float NdotL = max(dot(N, sunDir), 0.0);
    float wrap = NdotL * 0.7 + max(dot(N, sunDir) * 0.5 + 0.5, 0.0) * 0.3;

    float hemi = N.y * 0.5 + 0.5;
    vec3 ambient = mix(vec3(0.06, 0.05, 0.04), vec3(0.12, 0.16, 0.22), hemi) * ambientColor;

    vec3 litColor = albedo * (ambient + sunColor * wrap);

    if (snowActive > 0.1) {
        vec3 V = normalize(camPos - worldPos);
        vec3 H = normalize(sunDir + V);
        float specPow = max(dot(N, H), 0.0);
        specPow *= specPow; specPow *= specPow;
        specPow *= specPow; specPow *= specPow;
        specPow *= specPow;
        litColor += sunColor * specPow * snowActive * 0.06;
    }

    float glowElev = smoothstep(5000.0, 7500.0, elev);
    litColor += vec3(0.55, 0.30, 0.12) * glowElev * snowActive * NdotL * 0.08;

    float fogF = 1.0 - exp(-fogDensity * dist);
    float avgElev = elevMin + (worldPos.y + camPos.y) * 0.5 * elevScale;
    float heightDensity = exp(-max(avgElev - 1000.0, 0.0) * 0.00025);
    fogF *= mix(0.6, 1.0, heightDensity);

    vec3 viewDir = normalize(worldPos - camPos);
    float sunHaze = max(dot(viewDir, sunDir), 0.0);
    sunHaze = sunHaze * sunHaze * sunHaze * sunHaze * sunHaze * 0.2;

    vec3 scatter = vec3(0.52, 0.63, 0.78);
    vec3 warmHaze = mix(fogColor, vec3(0.88, 0.78, 0.62), sunHaze);
    vec3 atmosColor = mix(scatter, warmHaze, 0.4 + sunHaze * 3.0);

    if (enableFog > 0.5) {
        fogF = clamp(fogF, 0.0, 0.88);
        litColor = mix(litColor, atmosColor, fogF);
    }

    if (enableTonemap > 0.5) {
        vec3 x = litColor * 0.9;
        litColor = clamp(
            (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14),
            0.0, 1.0
        );
    }

    litColor = sqrt(litColor);

    finalColor = vec4(litColor, 1.0);
}
