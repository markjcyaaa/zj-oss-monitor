# Phase 0 探测报告

生成时间：2026-11-26T14:33:52.016594+08:00

## P0-1
```json
{
 "ms_list": {
  "Qwen": {
   "total_count": 471,
   "fetched": 471,
   "equal": true,
   "truncated": false,
   "sample": [
    "Qwen/Qwen3.8-27B",
    "Qwen/Qwen-Image-2.1-Turbo",
    "Qwen/Qwen3.8-Flash-Next",
    "Qwen/Qwen-Image-2.1",
    "Qwen/Qwen3.5-9B"
   ],
   "pages": 10
  },
  "inclusionAI": {
   "total_count": 262,
   "fetched": 262,
   "equal": true,
   "truncated": false,
   "sample": [
    "inclusionAI/Ling-3.2-air",
    "inclusionAI/Ling-3.1-flash",
    "inclusionAI/Ring-2.6-1T",
    "inclusionAI/LingSante-3.1-flash",
    "inclusionAI/Duo-1.0-causal-base"
   ],
   "pages": 6
  }
 },
 "ms_list_endpoint": "GET /openapi/v1/models?owner=&page_number=&page_size=50"
}
```

## P0-10
```json
{
 "stability": {
  "huggingface": {
   "success": 100,
   "fail": 0,
   "rate": 1.0,
   "elapsed_s": 53.1,
   "error_sample": []
  },
  "github": {
   "success": 100,
   "fail": 0,
   "rate": 1.0,
   "elapsed_s": 35.8,
   "error_sample": []
  }
 },
 "conclusion": "成功率>=95%"
}
```

## P0-11
```json
{
 "account_evidence": {
  "total_accounts": 32,
  "with_official_link": 0,
  "file": "reports/account_evidence.csv"
 },
 "note": "Agent 只填证据，verified 状态由人工确认"
}
```

## P0-12
```json
{
 "hf_structured_eval": {
  "checked": 25,
  "with_structured": 0,
  "models": [],
  "relevant_keys": []
 },
 "conclusion": "可得比例=0%"
}
```

## P0-13
```json
{
 "github_orgs": {
  "QwenLM": {
   "n_repos_page1": 62,
   "sample": [
    "QwenLM/Qwen",
    "QwenLM/Qwen-VL",
    "QwenLM/Qwen-Agent"
   ]
  },
  "deepseek-ai": {
   "n_repos_page1": 47,
   "sample": [
    "deepseek-ai/DeepSeek-Coder",
    "deepseek-ai/DreamCraft3D",
    "deepseek-ai/awesome-deepseek-coder"
   ]
  },
  "inclusionAI": {
   "n_repos_page1": 87,
   "sample": [
    "inclusionAI/Ling",
    "inclusionAI/PromptCoT",
    "inclusionAI/AWorld"
   ]
  },
  "manycore-research": {
   "n_repos_page1": 14,
   "sample": [
    "manycore-research/Structured3D",
    "manycore-research/awesome-holistic-3d",
    "manycore-research/faceformer"
   ]
  },
  "unitreerobotics": {
   "n_repos_page1": 60,
   "sample": [
    "unitreerobotics/Publications",
    "unitreerobotics/laikago_ros",
    "unitreerobotics/unitree_legged_sdk"
   ]
  },
  "westlake-repl": {
   "n_repos_page1": 25,
   "sample": [
    "westlake-repl/westlake-repl",
    "westlake-repl/deep-mutational-scan-evalation",
    "westlake-repl/MMseqsTemplate"
   ]
  }
 }
}
```

## P0-2
```json
{
 "ms_detail": {
  "Qwen/Qwen2.5-7B-Instruct": {
   "status": 200,
   "top_keys": [
    "Code",
    "Data",
    "Message",
    "RequestId",
    "Success"
   ],
   "data_keys": [
    "AigcAttributes",
    "AigcIsTop",
    "AigcType",
    "AlreadyStar",
    "ApplyMeta",
    "ApprovalMode",
    "ApprovalNotifyEmail",
    "Architectures",
    "Avatar",
    "Backbone",
    "BackendSupport",
    "BaseModel",
    "BaseModelRelation",
    "CardReady",
    "CardUnreadyReason",
    "CertificationCreateBy",
    "CertificationCreatedTime",
    "ChineseName",
    "CoverHeight",
    "CoverImages",
    "CoverWidth",
    "CreatedBy",
    "CreatedTime",
    "DashSdkParameter",
    "Datasets",
    "DemoAvailable",
    "DemoUnavailableReason",
    "Description",
    "Domain",
    "Downloads",
    "ExampleCodeAvailable",
    "ExampleCodeUnavailableReason",
    "ForbiddenVisibilityUpdate",
    "Frameworks",
    "FromSite",
    "Id",
    "Integrating",
    "IntegrationFailureLog",
    "IntegrationFailureReason",
    "IsAccessible",
    "IsCertification",
    "IsHot",
    "IsNewModel",
    "IsOnline",
    "IsPreTrain",
    "IsPublished",
    "IsTop",
    "Language",
    "LastUpdatedTime",
    "Libraries",
    "License",
    "LicenseLink",
    "LicenseName",
    "Meta",
    "Metrics",
    "ModelDetail",
    "ModelInfos",
    "ModelRevisions",
    "ModelSource",
    "ModelTools",
    "ModelType",
    "MuseInfo",
    "NEXA",
    "Name",
    "NewVersion",
    "NickName",
    "OfficialTags",
    "OpenAiSwingDeployInfo",
    "Organization",
    "PaiModelGalleryUrl",
    "PaiSdkParameter",
    "Path",
    "ProtectedMode",
    "ReadMeContent",
    "ReadMeTips",
    "RelatedArxivId",
    "RelatedPaper",
    "Revision",
    "Stars",
    "StorageSize",
    "Studios",
    "SubVisionFoundation",
    "SupportApiInference",
    "SupportDashDeployment",
    "SupportDashInference",
    "SupportDashTraining",
    "SupportDeployment",
    "SupportExperience",
    "SupportFinetuning",
    "SupportFlexTrain",
    "SupportInference",
    "SupportPaiModelGallery",
    "SupportPaiSdk",
    "SupportPivotEval",
    "SwingDeployInfo",
    "Tags",
    "Tasks",
    "Tools",
    "TriggerWords",
    "Visibility",
    "VisionFoundation",
    "_",
    "widgets"
   ]
  },
  "deepseek-ai/DeepSeek-R1": {
   "status": 200,
   "top_keys": [
    "Code",
    "Data",
    "Message",
    "RequestId",
    "Success"
   ],
   "data_keys": [
    "AigcAttributes",
    "AigcIsTop",
    "AigcType",
    "AlreadyStar",
    "ApplyMeta",
    "ApprovalMode",
    "ApprovalNotifyEmail",
    "Architectures",
    "Avatar",
    "Backbone",
    "BackendSupport",
    "BaseModel",
    "BaseModelRelation",
    "CardReady",
    "CardUnreadyReason",
    "CertificationCreateBy",
    "CertificationCreatedTime",
    "ChineseName",
    "CoverHeight",
    "CoverImages",
    "CoverWidth",
    "CreatedBy",
    "CreatedTime",
    "DashSdkParameter",
    "Datasets",
    "DemoAvailable",
    "DemoUnavailableReason",
    "Description",
    "Domain",
    "Downloads",
    "ExampleCodeAvailable",
    "ExampleCodeUnavailableReason",
    "ForbiddenVisibilityUpdate",
    "Frameworks",
    "FromSite",
    "Id",
    "Integrating",
    "IntegrationFailureLog",
    "IntegrationFailureReason",
    "IsAccessible",
    "IsCertification",
    "IsHot",
    "IsNewModel",
    "IsOnline",
    "IsPreTrain",
    "IsPublished",
    "IsTop",
    "Language",
    "LastUpdatedTime",
    "Libraries",
    "License",
    "LicenseLink",
    "LicenseName",
    "Meta",
    "Metrics",
    "ModelDetail",
    "ModelInfos",
    "ModelRevisions",
    "ModelSource",
    "ModelTools",
    "ModelType",
    "MuseInfo",
    "NEXA",
    "Name",
    "NewVersion",
    "NickName",
    "OfficialTags",
    "OpenAiSwingDeployInfo",
    "Organization",
    "PaiModelGalleryUrl",
    "PaiSdkParameter",
    "Path",
    "ProtectedMode",
    "ReadMeContent",
    "ReadMeTips",
    "RelatedArxivId",
    "RelatedPaper",
    "Revision",
    "Stars",
    "StorageSize",
    "Studios",
    "SubVisionFoundation",
    "SupportApiInference",
    "SupportDashDeployment",
    "SupportDashInference",
    "SupportDashTraining",
    "SupportDeployment",
    "SupportExperience",
    "SupportFinetuning",
    "SupportFlexTrain",
    "SupportInference",
    "SupportPaiModelGallery",
    "SupportPaiSdk",
    "SupportPivotEval",
    "SwingDeployInfo",
    "Tags",
    "Tasks",
    "Tools",
    "TriggerWords",
    "Visibility",
    "VisionFoundation",
    "_",
    "widgets"
   ]
  },
  "inclusionAI/Ling-3.2-air": {
   "status": 200,
   "top_keys": [
    "Code",
    "Data",
    "Message",
    "RequestId",
    "Success"
   ],
   "data_keys": [
    "AigcAttributes",
    "AigcIsTop",
    "AigcType",
    "AlreadyStar",
    "ApplyMeta",
    "ApprovalMode",
    "ApprovalNotifyEmail",
    "Architectures",
    "Avatar",
    "Backbone",
    "BackendSupport",
    "BaseModel",
    "BaseModelRelation",
    "CardReady",
    "CardUnreadyReason",
    "CertificationCreateBy",
    "CertificationCreatedTime",
    "ChineseName",
    "CoverHeight",
    "CoverImages",
    "CoverWidth",
    "CreatedBy",
    "CreatedTime",
    "DashSdkParameter",
    "Datasets",
    "DemoAvailable",
    "DemoUnavailableReason",
    "Description",
    "Domain",
    "Downloads",
    "ExampleCodeAvailable",
    "ExampleCodeUnavailableReason",
    "ForbiddenVisibilityUpdate",
    "Frameworks",
    "FromSite",
    "Id",
    "Integrating",
    "IntegrationFailureLog",
    "IntegrationFailureReason",
    "IsAccessible",
    "IsCertification",
    "IsHot",
    "IsNewModel",
    "IsOnline",
    "IsPreTrain",
    "IsPublished",
    "IsTop",
    "Language",
    "LastUpdatedTime",
    "Libraries",
    "License",
    "LicenseLink",
    "LicenseName",
    "Meta",
    "Metrics",
    "ModelDetail",
    "ModelInfos",
    "ModelRevisions",
    "ModelSource",
    "ModelTools",
    "ModelType",
    "MuseInfo",
    "NEXA",
    "Name",
    "NewVersion",
    "NickName",
    "OfficialTags",
    "OpenAiSwingDeployInfo",
    "Organization",
    "PaiModelGalleryUrl",
    "PaiSdkParameter",
    "Path",
    "ProtectedMode",
    "ReadMeContent",
    "ReadMeTips",
    "RelatedArxivId",
    "RelatedPaper",
    "Revision",
    "Stars",
    "StorageSize",
    "Studios",
    "SubVisionFoundation",
    "SupportApiInference",
    "SupportDashDeployment",
    "SupportDashInference",
    "SupportDashTraining",
    "SupportDeployment",
    "SupportExperience",
    "SupportFinetuning",
    "SupportFlexTrain",
    "SupportInference",
    "SupportPaiModelGallery",
    "SupportPaiSdk",
    "SupportPivotEval",
    "SwingDeployInfo",
    "Tags",
    "Tasks",
    "Tools",
    "TriggerWords",
    "Visibility",
    "VisionFoundation",
    "_",
    "widgets"
   ]
  },
  "Qwen/Qwen-Image-2.1-Turbo": {
   "status": 200,
   "top_keys": [
    "Code",
    "Data",
    "Message",
    "RequestId",
    "Success"
   ],
   "data_keys": [
    "AigcAttributes",
    "AigcIsTop",
    "AigcType",
    "AlreadyStar",
    "ApplyMeta",
    "ApprovalMode",
    "ApprovalNotifyEmail",
    "Architectures",
    "Avatar",
    "Backbone",
    "BackendSupport",
    "BaseModel",
    "BaseModelRelation",
    "CardReady",
    "CardUnreadyReason",
    "CertificationCreateBy",
    "CertificationCreatedTime",
    "ChineseName",
    "CoverHeight",
    "CoverImages",
    "CoverWidth",
    "CreatedBy",
    "CreatedTime",
    "DashSdkParameter",
    "Datasets",
    "DemoAvailable",
    "DemoUnavailableReason",
    "Description",
    "Domain",
    "Downloads",
    "ExampleCodeAvailable",
    "ExampleCodeUnavailableReason",
    "ForbiddenVisibilityUpdate",
    "Frameworks",
    "FromSite",
    "Id",
    "Integrating",
    "IntegrationFailureLog",
    "IntegrationFailureReason",
    "IsAccessible",
    "IsCertification",
    "IsHot",
    "IsNewModel",
    "IsOnline",
    "IsPreTrain",
    "IsPublished",
    "IsTop",
    "Language",
    "LastUpdatedTime",
    "Libraries",
    "License",
    "LicenseLink",
    "LicenseName",
    "Meta",
    "Metrics",
    "ModelDetail",
    "ModelInfos",
    "ModelRevisions",
    "ModelSource",
    "ModelTools",
    "ModelType",
    "MuseInfo",
    "NEXA",
    "Name",
    "NewVersion",
    "NickName",
    "OfficialTags",
    "OpenAiSwingDeployInfo",
    "Organization",
    "PaiModelGalleryUrl",
    "PaiSdkParameter",
    "Path",
    "ProtectedMode",
    "ReadMeContent",
    "ReadMeTips",
    "RelatedArxivId",
    "RelatedPaper",
    "Revision",
    "Stars",
    "StorageSize",
    "Studios",
    "SubVisionFoundation",
    "SupportApiInference",
    "SupportDashDeployment",
    "SupportDashInference",
    "SupportDashTraining",
    "SupportDeployment",
    "SupportExperience",
    "SupportFinetuning",
    "SupportFlexTrain",
    "SupportInference",
    "SupportPaiModelGallery",
    "SupportPaiSdk",
    "SupportPivotEval",
    "SwingDeployInfo",
    "Tags",
    "Tasks",
    "Tools",
    "TriggerWords",
    "Visibility",
    "VisionFoundation",
    "_",
    "widgets"
   ]
  },
  "AI-ModelScope/SpatialLM": {
   "status": 404
  }
 },
 "endpoint": "GET /api/v1/models/{owner}/{name}"
}
```

## P0-3
```json
{
 "ms_datasets": {
  "openapi datasets": {
   "status": 200,
   "body": "{\"success\":true,\"request_id\":\"40935692-2586-4ffd-868e-790fe8f3aaf4\",\"data\":{\"datasets\":[{\"id\":\"Qwen/BlenderWorld\",\"display_name\":\"BlenderWorld\",\"description\":\"\",\"file_size\":617253699,\"downloads\":1044476,\"likes\":102,\"license\":\"mit\",\"tasks\":[],\"created_at\":\"2026-10-15T06:29:23Z\",\"last_modified\":\"2026-10-15T21:53:34Z\",\"tags\":[\"license:mit\",\"custom_tag:harbor\",\"custom_tag:multimodal\",\"custom_tag:benchmark\",\"custom_tag:blender\",\"custom_tag:3d-generation\"],\"private\":false,\"gated\":false,\"login_required"
  }
 }
}
```

## P0-4
```json
{
 "ms_ratelimit": {
  "interval_s": 0.05,
  "note": "未触发限流，最低测试间隔 0.050s"
 },
 "codes_tail": [
  200,
  200,
  200,
  200,
  200,
  200,
  200,
  200,
  200,
  200
 ]
}
```

## P0-5
```json
{
 "hf_author_list": {
  "Qwen": {
   "status": 200,
   "count": 469
  },
  "deepseek-ai": {
   "status": 200,
   "count": 106
  },
  "inclusionAI": {
   "status": 200,
   "count": 253
  }
 },
 "method": "GET /api/models?author=&full=true&limit=1000，Link 头翻页"
}
```

## P0-6
```json
{
 "hf_derivative_filters": {
  "base_model:finetune:Qwen/Qwen2.5-7B-Instruct": {
   "status": 200,
   "count": 3284
  },
  "base_model:quantized:Qwen/Qwen2.5-7B-Instruct": {
   "status": 200,
   "count": 461
  },
  "base_model:adapter:Qwen/Qwen2.5-7B-Instruct": {
   "status": 200,
   "count": 3061
  },
  "base_model:merge:Qwen/Qwen2.5-7B-Instruct": {
   "status": 200,
   "count": 171
  }
 }
}
```

## P0-7
```json
{
 "hf_downloads_fields": {
  "downloads": null,
  "downloadsAllTime": null,
  "likes": null,
  "likesAllTime": null,
  "createdAt": null,
  "lastModified": null
 },
 "conclusion": "需进一步确认",
 "status": 400
}
```

## P0-8
```json
{
 "github": {
  "limit": 60,
  "remaining": 19,
  "reset_epoch": 1795676223,
  "note": "匿名额度 60/小时；带 Token 需人工提供（12 节未列，但 Secrets 属人工配置）"
 }
}
```

## P0-9
```json
{
 "opendigger_files": {
  "openrank.json": {
   "ok": 2,
   "not_found": 1
  },
  "activity.json": {
   "ok": 2,
   "not_found": 1
  },
  "participants.json": {
   "ok": 3,
   "not_found": 0
  },
  "contributors.json": {
   "ok": 3,
   "not_found": 0
  },
  "activity_contributors.json": {
   "ok": 0,
   "not_found": 3
  },
  "developer_openrank.json": {
   "ok": 0,
   "not_found": 3
  }
 },
 "openrank_hit_rate": {
  "QwenLM/Qwen2.5": 404,
  "QwenLM/Qwen3": 200,
  "deepseek-ai/DeepSeek-R1": 200,
  "deepseek-ai/DeepSeek-V3": 200,
  "inclusionAI/Ling": 200,
  "inclusionAI/AReaL": 200,
  "manycore-research/SpatialLM": 200,
  "unitreerobotics/unitree_rl_lab": 200,
  "westlake-repl/SaProt": 200,
  "zjunlp/OceanGPT": 200
 },
 "base_pattern": "https://oss.open-digger.cn/github/{owner}/{repo}/{metric}.json"
}
```
