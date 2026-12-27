aws s3 sync html/ s3://yougo.biz --delete
aws cloudfront create-invalidation --distribution-id EJZN2VO4RWSYP --paths "/*"